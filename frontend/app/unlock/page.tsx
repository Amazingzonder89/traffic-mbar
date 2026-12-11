import type { Metadata } from "next";
import { UnlockForm } from "./UnlockForm";

// Форма пароля для закрытых страниц городов (middleware.ts). Страница статическая: проверку делает сервер.
export const metadata: Metadata = { title: "Вход по паролю", robots: { index: false, follow: false } };
export default function UnlockPage() { return <UnlockForm />; }
