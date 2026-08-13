import * as React from "react";

export interface ButtonProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: "default" | "outline" | "ghost" | "secondary";
  size?: "default" | "sm" | "lg";
}

export function Button({
  className = "",
  variant = "default",
  size = "default",
  children,
  ...props
}: ButtonProps) {
  const base =
    "inline-flex items-center justify-center font-medium transition-all rounded-lg cursor-pointer focus-visible:outline-none disabled:opacity-50 disabled:pointer-events-none";
  
  const sizeStyles =
    size === "sm"
      ? "px-3 py-1.5 text-xs"
      : size === "lg"
      ? "px-5 py-2.5 text-sm font-semibold"
      : "px-4 py-2 text-xs sm:text-sm";

  const variantStyles =
    variant === "outline"
      ? "border border-[#8fd96c]/40 bg-[#8fd96c]/10 text-[#8fd96c] hover:bg-[#8fd96c]/20 hover:border-[#8fd96c]/60"
      : variant === "ghost"
      ? "bg-transparent text-[#96b19b] hover:bg-white/5 hover:text-[#eaf5e7]"
      : variant === "secondary"
      ? "bg-[#163022] text-[#eaf5e7] hover:bg-[#1f422f]"
      : "bg-gradient-to-r from-[#8fd96c] to-[#5dbb4c] text-[#06100a] font-semibold hover:opacity-95 shadow-[0_4px_16px_-4px_rgba(143,217,108,0.5)]";

  return (
    <button className={`${base} ${sizeStyles} ${variantStyles} ${className}`} {...props}>
      {children}
    </button>
  );
}
