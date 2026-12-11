// Закрытые паролем страницы городов (11.12.2026): отчёт города из LOCKED_PAGES (по умолчанию PQC — Фукуок)
// открывается только после ввода пароля. Пароль задаётся на сервере в .env (PAGE_PASSWORD) и в коде не лежит.
//
// Как это работает:
//   • закрыты страница города (/PQC/), её данные (/data/PQC.json, /api/report/PQC) — в любом регистре;
//   • без пропуска человек попадает на /unlock/ с формой пароля; форма отправляется сюда же (POST /unlock/);
//   • верный пароль → пропуск в cookie на 30 дней (HttpOnly). В cookie не пароль, а его отпечаток (HMAC),
//     поэтому смена пароля на сервере сразу отменяет все выданные пропуска;
//   • пароль на сервере не задан → страница закрыта для всех (лучше так, чем случайно открыта).
// В статической сборке (STATIC_EXPORT=1) middleware не работает — там закрытых страниц нет.
import { NextResponse, type NextRequest } from "next/server";

const COOKIE = "traffic_pass";
const DAYS = 30;
const locked = () => new Set((process.env.LOCKED_PAGES ?? "PQC").split(",").map((s) => s.trim().toUpperCase()).filter(Boolean));
const password = () => (process.env.PAGE_PASSWORD ?? "").trim();

/** Какой закрытый город запрашивают (страницу или её данные), "" — путь открыт. */
function lockedScope(path: string): string {
  const m = /^\/(?:data\/([A-Za-z]{3})\.json|api\/report\/([A-Za-z]{3})|([A-Za-z]{3}))\/?$/.exec(path);
  const scope = (m?.[1] ?? m?.[2] ?? m?.[3] ?? "").toUpperCase();
  return scope && locked().has(scope) ? scope : "";
}

async function passFor(pw: string): Promise<string> {
  const enc = new TextEncoder();
  const key = await crypto.subtle.importKey("raw", enc.encode(pw), { name: "HMAC", hash: "SHA-256" }, false, ["sign"]);
  const sig = await crypto.subtle.sign("HMAC", key, enc.encode("traffic.mbar.vn:page-pass:v1"));
  return [...new Uint8Array(sig)].map((b) => b.toString(16).padStart(2, "0")).join("");
}
/** Сравнение без раннего выхода — по времени ответа пароль не подобрать. */
function same(a: string, b: string): boolean {
  if (a.length !== b.length) return false;
  let d = 0;
  for (let i = 0; i < a.length; i++) d |= a.charCodeAt(i) ^ b.charCodeAt(i);
  return d === 0;
}
/** Куда вернуть после входа: только внутренний адрес закрытого города. */
const safeNext = (v: string | null) => (v && /^\/[A-Za-z]{3}\/?$/.test(v) ? v : "/");
/** Переход относительным адресом: сайт стоит за nginx, и абсолютный адрес увёл бы с https на http. */
const go = (path: string, status: 303 | 307) => new NextResponse(null, { status, headers: { Location: path, "Cache-Control": "no-store" } });
const unlockUrl = (next: string, e = "") => `/unlock/?next=${encodeURIComponent(next)}${e ? `&e=${e}` : ""}`;

export async function middleware(req: NextRequest) {
  const { pathname, searchParams } = req.nextUrl;
  const pw = password();

  // отправка формы пароля
  if (req.method === "POST" && /^\/unlock\/?$/.test(pathname)) {
    const form = await req.formData().catch(() => null);
    const typed = String(form?.get("password") ?? "");
    const next = safeNext(String(form?.get("next") ?? searchParams.get("next") ?? ""));
    if (pw && typed && same(await passFor(typed), await passFor(pw))) {
      const res = go(next, 303);
      const local = /^(localhost|127\.0\.0\.1)$/.test(req.nextUrl.hostname);
      res.cookies.set(COOKIE, await passFor(pw), { httpOnly: true, sameSite: "lax", secure: !local, path: "/", maxAge: DAYS * 86400 });
      return res;
    }
    await new Promise((r) => setTimeout(r, 800)); // перебор паролей становится медленным
    return go(unlockUrl(next, pw ? "1" : "2"), 303);
  }

  const scope = lockedScope(pathname);
  if (!scope) return NextResponse.next();
  const have = req.cookies.get(COOKIE)?.value ?? "";
  if (pw && have && same(have, await passFor(pw))) {
    const res = NextResponse.next();
    res.headers.set("Cache-Control", "private, no-store");
    return res;
  }
  // данные — отказ, страница — на форму пароля
  if (!/^\/[A-Za-z]{3}\/?$/.test(pathname)) return NextResponse.json({ detail: "password required" }, { status: 401, headers: { "Cache-Control": "no-store" } });
  return go(unlockUrl(`/${scope}/`, pw ? "" : "2"), 307);
}

export const config = { matcher: ["/((?!_next/|icon.svg|favicon.ico).*)"] };
