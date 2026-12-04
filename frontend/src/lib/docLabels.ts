/** "12 pages", "3 slides", "2 sheets", "8 chapters" or "Document", depending on the file type. */
export function countLabel(type: string | undefined, count: number): string {
  const unit: Record<string, string> = {
    pdf: "page",
    pptx: "slide",
    odp: "slide",
    xlsx: "sheet",
    ods: "sheet",
    epub: "chapter",
  };
  const u = type ? unit[type] : undefined;
  if (!u) return "Document";
  return `${count} ${u}${count === 1 ? "" : "s"}`;
}
