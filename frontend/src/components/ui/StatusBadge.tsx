export function StatusBadge({ active }: { active: boolean }) {
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-xs font-medium ${
        active
          ? "bg-[#477A65]/10 text-[#477A65]"
          : "border border-[#E8ECE9] bg-[#F7F8F6] text-[#858D88]"
      }`}
    >
      <span
        className={`h-1.5 w-1.5 rounded-full ${active ? "bg-[#477A65]" : "bg-[#858D88]"}`}
      />
      {active ? "Active" : "Inactive"}
    </span>
  );
}
