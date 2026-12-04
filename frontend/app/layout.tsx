import "./globals.css";
import { ToastProvider } from "@/components/ToastProvider";
export const metadata = {
  title: "FindIt – College Lost & Found",
  icons: { icon: "/favicon.ico" },
};
export default function RootLayout({ children }: { children: React.ReactNode }) {
  return <html lang="en"><body><ToastProvider>{children}</ToastProvider></body></html>;
}
