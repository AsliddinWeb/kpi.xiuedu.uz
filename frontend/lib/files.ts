/**
 * Tanlangan faylni darhol xotiraga ko'chiradi.
 * Brauzer faylni yuborish paytida diskdan qayta o'qiydi: oraliqda u o'chsa yoki o'zgarsa
 * (masalan, WinRAR arxividan tanlangan va vaqtinchalik papkadan o'chirilgan fayl) so'rov umuman jo'natilmaydi
 * va "Server bilan aloqa yo'q" xatosi chiqadi. Nusxa olinsa, bunday holat tanlash paytidayoq aniqlanadi.
 */
export async function copyToMemory(file: File): Promise<File | null> {
  try {
    return new File([await file.arrayBuffer()], file.name, { type: file.type, lastModified: file.lastModified });
  } catch {
    return null;
  }
}
