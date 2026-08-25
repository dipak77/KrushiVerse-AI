import { useEffect, useRef } from "react";

const FOCUSABLE = 'a[href], button:not([disabled]), textarea:not([disabled]), input:not([disabled]), select:not([disabled]), [tabindex]:not([tabindex="-1"])';

/**
 * D1 accessibility kit for modals/dialogs:
 *  - role="dialog" + aria-modal
 *  - Escape closes
 *  - Tab/Shift+Tab focus trapped inside the panel
 *  - focus moves to first focusable on open, restored to the opener on close
 *
 * Usage:
 *   const ref = useRef<HTMLDivElement>(null);
 *   const dialogProps = useA11yDialog(open, onClose, ref);
 *   <div {...dialogProps} ref={ref} className="...panel...">...</div>
 */
export function useA11yDialog<T extends HTMLElement = HTMLDivElement>(
  open: boolean,
  onClose: () => void,
  ref: React.RefObject<T | null>,
): { role: "dialog"; "aria-modal": true; tabIndex: -1 } {
  const openerRef = useRef<HTMLElement | null>(null);

  useEffect(() => {
    if (!open) return;
    openerRef.current = document.activeElement as HTMLElement;

    const panel = ref.current;
    const focusables = () =>
      Array.from(panel?.querySelectorAll<HTMLElement>(FOCUSABLE) ?? []).filter(
        (el) => el.offsetParent !== null || el === document.activeElement,
      );
    (focusables()[0] ?? panel)?.focus();

    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        e.stopPropagation();
        onClose();
        return;
      }
      if (e.key !== "Tab") return;
      const list = focusables();
      if (list.length === 0) return;
      const first = list[0]!;
      const last = list[list.length - 1]!;
      const active = document.activeElement as HTMLElement;
      if (e.shiftKey && (active === first || !panel?.contains(active))) {
        e.preventDefault();
        last.focus();
      } else if (!e.shiftKey && active === last) {
        e.preventDefault();
        first.focus();
      }
    };

    window.addEventListener("keydown", onKey, true);
    return () => {
      window.removeEventListener("keydown", onKey, true);
      openerRef.current?.focus?.();
    };
  }, [open, onClose, ref]);

  return { role: "dialog", "aria-modal": true, tabIndex: -1 };
}
