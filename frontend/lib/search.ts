/** Qidiruv uchun bir xil ko'rinish: "o'g'il", "oʻgʻil" va "o‘g‘il" farq qilmaydi. */
export const plain = (text: string) => text.trim().toLowerCase().replace(/[‘’ʻʼ`´]/g, "'");
