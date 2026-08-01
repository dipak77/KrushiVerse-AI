interface SectionHeadingProps {
  eyebrow: string;
  title: string;
  description: string;
}

export function SectionHeading({ eyebrow, title, description }: SectionHeadingProps) {
  return (
    <div className="space-y-1.5 max-w-2xl">
      <div className="inline-flex items-center gap-2 font-mono2 text-[10.5px] uppercase tracking-[0.2em] text-[#f4c04b]">
        <span className="h-1.5 w-1.5 rounded-full bg-[#f4c04b] kv-pulse" />
        {eyebrow}
      </div>
      <h2 className="text-2xl sm:text-3xl font-semibold tracking-tight text-[#eaf5e7]">
        {title}
      </h2>
      <p className="text-xs sm:text-sm text-[#96b19b] leading-relaxed">
        {description}
      </p>
    </div>
  );
}
