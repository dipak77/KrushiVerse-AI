import * as React from "react";

export function Badge({
  className = "",
  variant = "default",
  children,
  ...props
}: React.HTMLAttributes<HTMLDivElement> & { variant?: "default" | "secondary" | "outline" }) {
  const styles =
    variant === "secondary"
      ? "bg-[#163022] text-[#8fd96c] border border-[rgba(154,205,162,0.2)]"
      : variant === "outline"
      ? "border border-[rgba(154,205,162,0.3)] text-[#96b19b]"
      : "bg-[#f4c04b]/15 text-[#f4c04b] border border-[#f4c04b]/30";

  return (
    <span
      className={`inline-flex items-center rounded-md px-2.5 py-0.5 text-xs font-medium font-mono2 transition-colors ${styles} ${className}`}
      {...props}
    >
      {children}
    </span>
  );
}
