// Privacy-preserving usage counters kept in an optional Cloudflare D1 binding (STATS).
// Raw Telegram IDs are never stored: each chat ID is replaced by an HMAC-SHA-256
// keyed with a Worker secret, so the stored value cannot be reversed or matched
// against known IDs without that secret. Only per-day activity and per-day
// command totals are kept; daily rows older than RETENTION_DAYS are removed.

const RETENTION_DAYS = 90;
const TURKEY_OFFSET_MS = 3 * 60 * 60 * 1000;
const SCHEMA = [
  "CREATE TABLE IF NOT EXISTS users (user_hash TEXT PRIMARY KEY, first_day TEXT NOT NULL, last_day TEXT NOT NULL)",
  "CREATE TABLE IF NOT EXISTS daily_users (day TEXT NOT NULL, user_hash TEXT NOT NULL, PRIMARY KEY (day, user_hash))",
  "CREATE TABLE IF NOT EXISTS daily_commands (day TEXT NOT NULL, command TEXT NOT NULL, total INTEGER NOT NULL, PRIMARY KEY (day, command))",
];

const schemaReady = new WeakMap();
const hashKeys = new Map();

export function turkeyDay(now = Date.now(), offsetDays = 0) {
  return new Date(now + TURKEY_OFFSET_MS + offsetDays * 86400000).toISOString().slice(0, 10);
}

function ensureSchema(db) {
  if (!schemaReady.has(db)) {
    const ready = db.batch(SCHEMA.map(sql => db.prepare(sql)));
    ready.catch(() => schemaReady.delete(db));
    schemaReady.set(db, ready);
  }
  return schemaReady.get(db);
}

async function userHash(chatId, secret) {
  let key = hashKeys.get(secret);
  if (!key) {
    key = crypto.subtle.importKey(
      "raw", new TextEncoder().encode(`usage-stats:${secret}`),
      { name: "HMAC", hash: "SHA-256" }, false, ["sign"],
    );
    hashKeys.set(secret, key);
  }
  const signature = await crypto.subtle.sign("HMAC", await key, new TextEncoder().encode(String(chatId)));
  return Array.from(new Uint8Array(signature), byte => byte.toString(16).padStart(2, "0")).join("");
}

function secretFor(env) {
  return env.STATS_HASH_SECRET || env.TELEGRAM_WEBHOOK_SECRET;
}

export function statsEnabled(env) {
  return Boolean(env.STATS && secretFor(env));
}

export async function recordUsage(env, chatId, command, now = Date.now()) {
  if (!statsEnabled(env)) return;
  try {
    const db = env.STATS;
    await ensureSchema(db);
    const day = turkeyDay(now);
    const hash = await userHash(chatId, secretFor(env));
    const statements = [
      db.prepare("INSERT INTO users (user_hash, first_day, last_day) VALUES (?1, ?2, ?2) "
        + "ON CONFLICT (user_hash) DO UPDATE SET last_day = excluded.last_day").bind(hash, day),
      db.prepare("INSERT OR IGNORE INTO daily_users (day, user_hash) VALUES (?1, ?2)").bind(day, hash),
      db.prepare("INSERT INTO daily_commands (day, command, total) VALUES (?1, ?2, 1) "
        + "ON CONFLICT (day, command) DO UPDATE SET total = total + 1").bind(day, command),
    ];
    // Prune old daily rows roughly once in fifty updates to keep writes low.
    if (Math.random() < 0.02) {
      const cutoff = turkeyDay(now, -RETENTION_DAYS);
      statements.push(db.prepare("DELETE FROM daily_users WHERE day < ?1").bind(cutoff));
      statements.push(db.prepare("DELETE FROM daily_commands WHERE day < ?1").bind(cutoff));
    }
    await db.batch(statements);
  } catch {
    console.warn("Usage counter could not be updated.");
  }
}

export async function statsReport(env, now = Date.now()) {
  if (!statsEnabled(env)) {
    return "İstatistik • Kullanıcılar\n\nSayaç henüz bağlı değil. Kurulum adımları deploy/CLOUDFLARE.md içinde.";
  }
  const db = env.STATS;
  await ensureSchema(db);
  const today = turkeyDay(now);
  const week = turkeyDay(now, -6);
  const month = turkeyDay(now, -29);
  const count = (sql, ...values) => db.prepare(sql).bind(...values);
  const [total, todayActive, weekActive, monthActive, weekNew, commands, since] = await db.batch([
    count("SELECT COUNT(*) AS n FROM users"),
    count("SELECT COUNT(*) AS n FROM daily_users WHERE day = ?1", today),
    count("SELECT COUNT(DISTINCT user_hash) AS n FROM daily_users WHERE day >= ?1", week),
    count("SELECT COUNT(DISTINCT user_hash) AS n FROM daily_users WHERE day >= ?1", month),
    count("SELECT COUNT(*) AS n FROM users WHERE first_day >= ?1", week),
    count("SELECT command, SUM(total) AS n FROM daily_commands WHERE day >= ?1 GROUP BY command ORDER BY n DESC, command", week),
    count("SELECT MIN(first_day) AS day FROM users"),
  ]);
  const value = result => Number(result.results?.[0]?.n || 0);
  const commandLines = (commands.results || []).map(row => `• /${row.command}: ${Number(row.n)}`);
  const start = since.results?.[0]?.day;
  return [
    "İstatistik • Kullanıcılar",
    "",
    `• Toplam tekil kullanıcı: ${value(total)}`,
    `• Bugün aktif: ${value(todayActive)}`,
    `• Son 7 gün aktif: ${value(weekActive)}`,
    `• Son 30 gün aktif: ${value(monthActive)}`,
    `• Son 7 günde yeni: ${value(weekNew)}`,
    "",
    "Komutlar • Son 7 gün",
    ...(commandLines.length ? commandLines : ["• Henüz kayıt yok"]),
    "",
    `Not: Sayım ${start || today} tarihinde başladı. Yönetici hesabı sayılmaz; kimlikler ham saklanmaz.`,
  ].join("\n");
}
