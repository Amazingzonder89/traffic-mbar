"use client";
import { useEffect, useState } from "react";
import { usePrefs } from "@/lib/prefs";
import { Button, Card } from "@/components/ui/primitives";

const TEXT = {
  ru: { title: "Страница закрыта паролем", body: "Введите пароль, чтобы открыть отчёт.", label: "Пароль", go: "Открыть", wrong: "Пароль не подошёл. Попробуйте ещё раз.", unset: "Пароль на сервере ещё не задан — страница закрыта." },
  en: { title: "This page is password-protected", body: "Enter the password to open the report.", label: "Password", go: "Open", wrong: "Wrong password. Try again.", unset: "No password is set on the server yet — the page stays closed." },
  vi: { title: "Trang này được bảo vệ bằng mật khẩu", body: "Nhập mật khẩu để mở báo cáo.", label: "Mật khẩu", go: "Mở", wrong: "Sai mật khẩu. Vui lòng thử lại.", unset: "Máy chủ chưa đặt mật khẩu — trang vẫn đóng." },
} as const;

export function UnlockForm() {
  const { lang } = usePrefs();
  const t = TEXT[lang as keyof typeof TEXT] ?? TEXT.ru;
  // адрес читаем в браузере: страница статическая и одна на все закрытые города
  const [q, setQ] = useState({ next: "/", e: "" });
  useEffect(() => {
    const p = new URLSearchParams(window.location.search);
    setQ({ next: p.get("next") ?? "/", e: p.get("e") ?? "" });
  }, []);
  return (
    <div className="mx-auto max-w-page px-4 py-16 sm:px-6">
      <Card className="mx-auto max-w-sm p-6">
        <h1 className="text-lg font-semibold text-ink">{t.title}</h1>
        <p className="mt-1 text-sm text-muted">{t.body}</p>
        <form method="post" action="/unlock/" className="mt-5 space-y-3">
          <input type="hidden" name="next" value={q.next} />
          <label className="block text-sm text-muted">
            {t.label}
            <input name="password" type="password" required autoFocus autoComplete="current-password"
              className="mt-1 block h-11 w-full rounded-md border border-line bg-surface px-3 text-base text-ink outline-none focus:border-accent" />
          </label>
          {q.e === "1" && <p role="alert" className="text-sm text-negative">{t.wrong}</p>}
          {q.e === "2" && <p role="alert" className="text-sm text-negative">{t.unset}</p>}
          <Button type="submit" variant="primary" className="w-full">{t.go}</Button>
        </form>
      </Card>
    </div>
  );
}
