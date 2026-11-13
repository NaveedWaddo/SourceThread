export function uploadLimit(filename: string) {
  return filename.toLowerCase().endsWith(".pdf") ? 4 * 1024 * 1024 : 256 * 1024;
}
export const uploadHelp = "UTF-8 .txt up to 256 KiB or a text-based PDF up to 4 MiB and 150 pages.";
