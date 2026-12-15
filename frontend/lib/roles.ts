/** Ko'rsatiladigan rol: dars beradigan oddiy xodim "O'qituvchi" deb yoziladi (rol o'zi o'zgarmaydi). */
export const roleKey = (u: { role: string; is_teacher?: boolean }) => (u.role === "employee" && u.is_teacher ? "teacher" : u.role);
