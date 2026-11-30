import React from "react";
import { Card } from "./ui";
export default function AuthLayout({ title, children }: { title: string; children: React.ReactNode }) {
  return <div className="flex min-h-screen items-center justify-center bg-lav/30 p-4"><Card className="w-full max-w-md"><h1 className="mb-1 text-2xl font-bold">FindIt</h1><p className="mb-5 text-lg">{title}</p>{children}</Card></div>;
}
