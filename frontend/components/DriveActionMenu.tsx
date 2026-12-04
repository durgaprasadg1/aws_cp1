"use client";

import { useLayoutEffect, useRef, useState } from "react";
import type { ReactNode } from "react";
import { createPortal } from "react-dom";

type DriveFile = { fileId: string; name: string; kind: "file" | "folder"; starred: boolean };
type DriveView = "my" | "starred" | "trash";
type Props = {
  file: DriveFile;
  view: DriveView;
  onOpen: () => void;
  onDownload: () => void;
  onShare: () => void;
  onRename: () => void;
  onMove: () => void;
  onStar: () => void;
  onTrash: () => void;
  onRestore: () => void;
  onDelete: () => void;
};
type MenuAction = { label: string; icon: string; run: () => void; danger?: boolean; separator?: boolean };

function Icon({ kind }: { kind: string }) {
  const paths: Record<string, ReactNode> = {
    open: <><path d="M3 12s3.2-6 9-6 9 6 9 6-3.2 6-9 6-9-6-9-6Z" /><circle cx="12" cy="12" r="2.5" /></>,
    download: <><path d="M12 3v11m0 0 4-4m-4 4-4-4" /><path d="M5 15v5h14v-5" /></>,
    share: <><circle cx="18" cy="5" r="2.5" /><circle cx="6" cy="12" r="2.5" /><circle cx="18" cy="19" r="2.5" /><path d="m8.3 10.8 7.4-4.5m-7.4 7.9 7.4 4.1" /></>,
    rename: <><path d="m4 16.5-.8 4.3 4.3-.8L19 8.5 15.5 5 4 16.5Z" /><path d="m13.8 6.7 3.5 3.5" /></>,
    move: <><path d="M3 7a2 2 0 0 1 2-2h5l2 2h7a2 2 0 0 1 2 2v10H3V7Z" /><path d="M12 10v6m0 0-2.5-2.5M12 16l2.5-2.5" /></>,
    star: <path d="m12 3 2.8 5.7 6.2.9-4.5 4.4 1.1 6.2-5.6-3-5.6 3 1.1-6.2L3 9.6l6.2-.9L12 3Z" />,
    trash: <><path d="M4 7h16M9 7V4h6v3m3 0-.8 13H6.8L6 7" /><path d="M10 11v5m4-5v5" /></>,
    restore: <><path d="M3 12a9 9 0 1 0 2.6-6.4L3 8" /><path d="M3 3v5h5m4-1v5l3 2" /></>,
    delete: <><path d="M4 7h16M9 7V4h6v3m3 0-.8 13H6.8L6 7" /><path d="m10 11 4 4m0-4-4 4" /></>,
  };
  return <svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" className="h-[18px] w-[18px] shrink-0">{paths[kind]}</svg>;
}

export default function DriveActionMenu(props: Props) {
  const [open, setOpen] = useState(false);
  const [position, setPosition] = useState<{ top: number; left: number } | null>(null);
  const triggerRef = useRef<HTMLButtonElement>(null);
  const menuRef = useRef<HTMLDivElement>(null);

  const actions: MenuAction[] = props.view === "trash"
    ? [
        { label: "Restore", icon: "restore", run: props.onRestore },
        { label: "Delete forever", icon: "delete", run: props.onDelete, danger: true, separator: true },
      ]
    : [
        { label: props.file.kind === "folder" ? "Open folder" : "Open / Preview", icon: "open", run: props.onOpen },
        ...(props.file.kind === "file" ? [
          { label: "Download", icon: "download", run: props.onDownload },
          { label: "Share", icon: "share", run: props.onShare, separator: true },
        ] : []),
        { label: "Rename", icon: "rename", run: props.onRename, separator: props.file.kind === "folder" },
        { label: "Move to folder", icon: "move", run: props.onMove },
        { label: props.file.starred ? "Remove from Starred" : "Add to Starred", icon: "star", run: props.onStar, separator: true },
        { label: "Move to Trash", icon: "trash", run: props.onTrash, danger: true, separator: true },
      ];

  useLayoutEffect(() => {
    if (!open) return;
    const updatePosition = () => {
      const trigger = triggerRef.current;
      const menu = menuRef.current;
      if (!trigger || !menu) return;
      const rect = trigger.getBoundingClientRect();
      const width = menu.offsetWidth;
      const height = menu.offsetHeight;
      const left = Math.max(8, Math.min(window.innerWidth - width - 8, rect.right - width));
      const preferredTop = rect.bottom + height + 8 <= window.innerHeight
        ? rect.bottom + 6
        : rect.top - height - 6;
      const top = Math.max(8, Math.min(preferredTop, window.innerHeight - height - 8));
      setPosition({ top, left });
    };
    const closeOnOutside = (event: PointerEvent) => {
      const target = event.target as Node;
      if (!triggerRef.current?.contains(target) && !menuRef.current?.contains(target)) setOpen(false);
    };
    const close = () => setOpen(false);
    updatePosition();
    document.addEventListener("pointerdown", closeOnOutside);
    document.addEventListener("keydown", onKeyDown);
    window.addEventListener("resize", close);
    window.addEventListener("scroll", close, true);
    return () => {
      document.removeEventListener("pointerdown", closeOnOutside);
      document.removeEventListener("keydown", onKeyDown);
      window.removeEventListener("resize", close);
      window.removeEventListener("scroll", close, true);
    };
    function onKeyDown(event: KeyboardEvent) {
      if (event.key === "Escape") setOpen(false);
    }
  }, [open, props.file.fileId, props.view]);

  return <>
    <button
      ref={triggerRef}
      type="button"
      aria-label={`More actions for ${props.file.name}`}
      aria-haspopup="menu"
      aria-expanded={open}
      onClick={() => { setPosition(null); setOpen(value => !value); }}
      className="inline-flex h-9 w-9 items-center justify-center rounded-full text-slate-600 transition hover:bg-slate-100 hover:text-slate-950 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blue-600"
    >
      <svg aria-hidden="true" viewBox="0 0 24 24" className="h-5 w-5" fill="currentColor"><circle cx="5" cy="12" r="1.7" /><circle cx="12" cy="12" r="1.7" /><circle cx="19" cy="12" r="1.7" /></svg>
    </button>
    {open && typeof document !== "undefined" && createPortal(
      <div
        ref={menuRef}
        role="menu"
        aria-label={`Actions for ${props.file.name}`}
        className="fixed z-[100] max-h-[80vh] w-60 overflow-y-auto rounded-xl border border-slate-200 bg-white p-2 text-sm shadow-xl"
        style={{ top: position?.top ?? 0, left: position?.left ?? 0, visibility: position ? "visible" : "hidden" }}
      >
        {actions.map(action => <div key={action.label} className={action.separator ? "mt-1 border-t border-slate-100 pt-1" : ""}>
          <button
            type="button"
            role="menuitem"
            onClick={() => { setOpen(false); action.run(); }}
            className={`flex w-full items-center gap-3 rounded-lg px-3 py-2.5 text-left transition focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blue-600 ${action.danger ? "text-red-700 hover:bg-red-50" : "text-slate-700 hover:bg-slate-100"}`}
          >
            <Icon kind={action.icon} />
            <span>{action.label}</span>
          </button>
        </div>)}
      </div>,
      document.body,
    )}
  </>;
}
