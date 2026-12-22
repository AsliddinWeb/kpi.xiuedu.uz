from fastapi import Request

SUPPORTED_LOCALES = ("uz", "ru", "en")
DEFAULT_LOCALE = "uz"

MESSAGES: dict[str, dict[str, str]] = {
    "invalid_credentials": {
        "uz": "Email yoki parol noto'g'ri",
        "ru": "Неверный email или пароль",
        "en": "Invalid email or password",
    },
    "not_authenticated": {
        "uz": "Tizimga kirilmagan",
        "ru": "Вы не авторизованы",
        "en": "Not authenticated",
    },
    "invalid_token": {
        "uz": "Token yaroqsiz yoki muddati o'tgan",
        "ru": "Токен недействителен или истёк",
        "en": "Invalid or expired token",
    },
    "invalid_token_type": {
        "uz": "Noto'g'ri token turi",
        "ru": "Неверный тип токена",
        "en": "Invalid token type",
    },
    "user_not_found_or_inactive": {
        "uz": "Foydalanuvchi topilmadi yoki faol emas",
        "ru": "Пользователь не найден или неактивен",
        "en": "User not found or inactive",
    },
    "refresh_token_missing": {
        "uz": "Refresh token topilmadi",
        "ru": "Refresh-токен не найден",
        "en": "Refresh token not found",
    },
    "refresh_token_invalid": {
        "uz": "Refresh token yaroqsiz yoki muddati o'tgan",
        "ru": "Refresh-токен недействителен или истёк",
        "en": "Refresh token is invalid or expired",
    },
    "not_enough_permissions": {
        "uz": "Ruxsat yetarli emas",
        "ru": "Недостаточно прав",
        "en": "Not enough permissions",
    },
    "setup_already_completed": {
        "uz": "Boshlang'ich sozlash allaqachon yakunlangan",
        "ru": "Первоначальная настройка уже завершена",
        "en": "Initial setup has already been completed",
    },
    "logo_not_found": {
        "uz": "Logotip topilmadi",
        "ru": "Логотип не найден",
        "en": "Logo not found",
    },
    "hemis_sync_no_identifier": {
        "uz": "Bu xodim HEMIS bilan bog'lanmagan (employee_id_number yo'q) - sinxronlash mumkin emas",
        "ru": "Этот сотрудник не связан с HEMIS (нет employee_id_number) - синхронизация невозможна",
        "en": "This employee has no HEMIS link (no employee_id_number) - cannot sync",
    },
    "department_not_found": {
        "uz": "Bo'lim topilmadi",
        "ru": "Отдел не найден",
        "en": "Department not found",
    },
    "department_in_use": {
        "uz": "Bo'limni o'chirib bo'lmaydi: unda lavozim, kichik bo'lim yoki xodim bor",
        "ru": "Невозможно удалить отдел: в нём есть должности, дочерние отделы или сотрудники",
        "en": "Cannot delete department: it has positions, sub-departments, or employees",
    },
    "manager_self": {
        "uz": "Xodim o'ziga o'zi rahbar bo'la olmaydi",
        "ru": "Сотрудник не может быть руководителем самому себе",
        "en": "An employee cannot be their own manager",
    },
    "department_invalid_parent": {
        "uz": "Bo'linma o'ziga yoki o'z ichidagi bo'linmaga bo'ysuna olmaydi",
        "ru": "Подразделение не может подчиняться себе или своему же подразделению",
        "en": "A unit cannot report to itself or to one of its own sub-units",
    },
    "position_not_found": {
        "uz": "Lavozim topilmadi",
        "ru": "Должность не найдена",
        "en": "Position not found",
    },
    "position_in_use": {
        "uz": "Lavozimni o'chirib bo'lmaydi: unga xodim biriktirilgan",
        "ru": "Невозможно удалить должность: на неё назначены сотрудники",
        "en": "Cannot delete position: employees are assigned to it",
    },
    "hemis_number_taken": {
        "uz": "Bu HEMIS xodim raqami boshqa foydalanuvchiga biriktirilgan",
        "ru": "Этот номер сотрудника HEMIS уже привязан к другому пользователю",
        "en": "This HEMIS employee number is already linked to another user",
    },
    "email_already_exists": {
        "uz": "Bu email bilan foydalanuvchi allaqachon mavjud",
        "ru": "Пользователь с таким email уже существует",
        "en": "A user with this email already exists",
    },
    "manager_not_found": {
        "uz": "Ko'rsatilgan rahbar topilmadi",
        "ru": "Указанный руководитель не найден",
        "en": "The specified manager was not found",
    },
    "position_department_mismatch": {
        "uz": "Lavozim ko'rsatilgan bo'limga tegishli emas",
        "ru": "Должность не принадлежит указанному отделу",
        "en": "The position does not belong to the specified department",
    },
    "user_not_found": {
        "uz": "Foydalanuvchi topilmadi",
        "ru": "Пользователь не найден",
        "en": "User not found",
    },
    "excel_missing_columns": {
        "uz": "Excel faylda kerakli ustunlar yo'q: email, full_name, role",
        "ru": "В Excel-файле отсутствуют обязательные столбцы: email, full_name, role",
        "en": "The Excel file is missing required columns: email, full_name, role",
    },
    "excel_unreadable": {
        "uz": "Excel faylni o'qib bo'lmadi",
        "ru": "Не удалось прочитать Excel-файл",
        "en": "Could not read the Excel file",
    },
    "row_missing_required_fields": {
        "uz": "email va full_name maydonlari to'ldirilishi shart",
        "ru": "Поля email и full_name обязательны для заполнения",
        "en": "The email and full_name fields are required",
    },
    "incorrect_current_password": {
        "uz": "Joriy parol noto'g'ri",
        "ru": "Текущий пароль неверен",
        "en": "The current password is incorrect",
    },
    "invalid_role": {
        "uz": "Rol faqat 'manager' yoki 'employee' bo'lishi mumkin",
        "ru": "Роль может быть только 'manager' или 'employee'",
        "en": "Role must be either 'manager' or 'employee'",
    },
    "template_max_score_mismatch": {
        "uz": "Bonusdan tashqari kategoriyalarning maksimal balli yig'indisi 100 bo'lishi shart",
        "ru": "Сумма максимальных баллов небонусных категорий должна равняться 100",
        "en": "Non-bonus categories' max scores must add up to 100",
    },
    "category_max_score_mismatch": {
        "uz": "Kategoriya ichidagi ko'rsatkichlar balli yig'indisi kategoriya maksimal balliga teng bo'lishi shart",
        "ru": "Сумма баллов показателей внутри категории должна равняться максимальному баллу категории",
        "en": "The indicators' max scores within a category must add up to the category's max score",
    },
    "kpi_template_not_found": {
        "uz": "KPI shabloni topilmadi",
        "ru": "Шаблон KPI не найден",
        "en": "KPI template not found",
    },
    "kpi_result_not_found": {
        "uz": "KPI natijasi topilmadi",
        "ru": "Результат KPI не найден",
        "en": "KPI result not found",
    },
    "kpi_template_in_use": {
        "uz": "Shablonni o'zgartirib/o'chirib bo'lmaydi: unga tegishli ko'rsatkichlar bo'yicha arizalar mavjud",
        "ru": "Невозможно изменить/удалить шаблон: по его показателям уже есть заявки",
        "en": "Cannot modify/delete this template: applications already exist for its indicators",
    },
    "kpi_category_not_found": {
        "uz": "KPI kategoriyasi topilmadi",
        "ru": "Категория KPI не найдена",
        "en": "KPI category not found",
    },
    "indicator_not_found": {
        "uz": "Ko'rsatkich topilmadi",
        "ru": "Показатель не найден",
        "en": "Indicator not found",
    },
    "ariza_file_required": {
        "uz": "Bu ko'rsatkich uchun kamida bitta dalil-hujjat (fayl) yuklash shart",
        "ru": "Для этого показателя необходимо загрузить хотя бы один файл-подтверждение",
        "en": "At least one evidence file is required for this indicator",
    },
    "ariza_not_found": {
        "uz": "Ariza topilmadi",
        "ru": "Заявка не найдена",
        "en": "Application not found",
    },
    "invalid_status": {
        "uz": "Noto'g'ri holat qiymati",
        "ru": "Неверное значение статуса",
        "en": "Invalid status value",
    },
    "score_exceeds_max": {
        "uz": "Berilgan ball ko'rsatkichning maksimal balidan oshmasligi kerak",
        "ru": "Выставленный балл не может превышать максимальный балл показателя",
        "en": "The awarded score cannot exceed the indicator's max score",
    },
    "file_not_found": {
        "uz": "Fayl topilmadi",
        "ru": "Файл не найден",
        "en": "File not found",
    },
    "user_restricted": {
        "uz": "Sizga yangi ariza topshirish vaqtincha taqiqlangan",
        "ru": "Вам временно запрещено подавать новые заявки",
        "en": "You are temporarily restricted from submitting new applications",
    },
    "work_plan_already_exists": {
        "uz": "Siz bu davr uchun allaqachon ish rejasi yaratgansiz",
        "ru": "У вас уже есть рабочий план на этот период",
        "en": "You already have a work plan for this period",
    },
    "work_plan_not_found": {
        "uz": "Ish rejasi topilmadi",
        "ru": "Рабочий план не найден",
        "en": "Work plan not found",
    },
    "work_plan_teachers_only": {
        "uz": "Shaxsiy ish reja faqat dars beradigan xodimlar uchun tuziladi",
        "ru": "Индивидуальный план составляют только преподаватели",
        "en": "Only teaching staff make a personal work plan",
    },
    "work_plan_current_year_only": {
        "uz": "Ish reja faqat joriy o'quv yili uchun tuziladi",
        "ru": "План составляется только на текущий учебный год",
        "en": "A work plan can only be made for the current academic year",
    },
    "work_plan_bad_type": {
        "uz": "Ish turi bu bo'limga mos emas",
        "ru": "Вид работы не подходит к этому разделу",
        "en": "This type of work does not belong to the section",
    },
    "work_plan_too_many": {
        "uz": "Bu ish turi bo'yicha ko'pi bilan {max} {unit} rejalashtiriladi",
        "ru": "По этому виду работ можно запланировать не более {max} ({unit})",
        "en": "At most {max} ({unit}) can be planned for this type of work",
    },
    "work_plan_score_too_high": {
        "uz": "Bu bandning eng yuqori bali {max}",
        "ru": "Максимальный балл по этому пункту: {max}",
        "en": "The maximum score for this item is {max}",
    },
    "work_plan_locked": {
        "uz": "Reja ko'rib chiqilmoqda yoki yopilgan, uni hozir o'zgartirib bo'lmaydi",
        "ru": "План на рассмотрении или закрыт, сейчас изменить его нельзя",
        "en": "The plan is under review or closed and cannot be changed now",
    },
    "work_plan_not_running": {
        "uz": "Bajarilishni faqat tasdiqlangan rejada belgilash mumkin",
        "ru": "Отмечать выполнение можно только в утверждённом плане",
        "en": "Progress can only be recorded in an approved plan",
    },
    "work_plan_wrong_step": {
        "uz": "Reja holati o'zgargan. Sahifani yangilab, qayta ko'ring",
        "ru": "Состояние плана изменилось. Обновите страницу",
        "en": "The plan has moved on. Refresh the page and look again",
    },
    "work_plan_sections_missing": {
        "uz": "Rejada o'quv yuklamasi, o'quv-uslubiy, ilmiy-tadqiqot va ustoz-shogird ishlarining har biridan kamida bittasi bo'lishi kerak",
        "ru": "В плане должна быть хотя бы одна запись в каждом разделе: учебная нагрузка, учебно-методическая, научная работа и наставничество",
        "en": "The plan needs at least one entry in each section: teaching, methodical, research and mentoring",
    },
    "work_plan_report_too_early": {
        "uz": "Yillik hisobot {date} dan boshlab topshiriladi",
        "ru": "Годовой отчёт принимается с {date}",
        "en": "The annual report opens on {date}",
    },
    "work_plan_bad_due": {
        "uz": "Tugatish muddati bugundan {date} gacha bo'lishi kerak",
        "ru": "Срок должен быть от сегодняшнего дня до {date}",
        "en": "The due date must be between today and {date}",
    },
    "work_plan_proposals_open": {
        "uz": "Qo'shimcha ishlar bo'yicha rahbar javobi hali kelmagan. Javobini kuting yoki taklifni o'chiring",
        "ru": "Руководитель ещё не ответил по дополнительным работам. Дождитесь ответа или удалите предложение",
        "en": "Your head has not answered on the extra items yet. Wait for the answer or remove the proposal",
    },
    "work_plan_review_first": {
        "uz": "Avval 2-semestr xulosasini yozing, keyin hisobotni qabul qilasiz",
        "ru": "Сначала напишите заключение за 2-й семестр, затем примите отчёт",
        "en": "Write the second-semester review first, then accept the report",
    },
    "work_plan_review_too_early": {
        "uz": "Bu semestr xulosasi {date} dan boshlab yoziladi",
        "ru": "Заключение за этот семестр пишется с {date}",
        "en": "The review for this semester opens on {date}",
    },
    "work_plan_hemis_failed": {
        "uz": "HEMIS javob bermadi. Birozdan keyin qayta urinib ko'ring",
        "ru": "HEMIS не отвечает. Попробуйте чуть позже",
        "en": "HEMIS did not respond. Try again shortly",
    },
    "summary_not_found": {
        "uz": "Sarhisob topilmadi",
        "ru": "Сводка не найдена",
        "en": "Summary not found",
    },
    "correction_plan_active_exists": {
        "uz": "Bu xodimda faol tuzatish rejasi bor - avval uni yakunlang",
        "ru": "У сотрудника уже есть активный план исправления - сначала завершите его",
        "en": "This employee already has an active correction plan - resolve it first",
    },
    "ariza_deadline_passed": {
        "uz": "Ariza topshirish muddati o'tib ketgan",
        "ru": "Срок подачи заявок истёк",
        "en": "The ariza submission deadline has passed",
    },
    "correction_plan_not_found": {
        "uz": "Tuzatish rejasi topilmadi",
        "ru": "План исправления не найден",
        "en": "Correction plan not found",
    },
    "force_majeure_not_found": {
        "uz": "Fors-major bildirishnomasi topilmadi",
        "ru": "Уведомление о форс-мажоре не найдено",
        "en": "Force-majeure declaration not found",
    },
    "incentive_not_found": {
        "uz": "Rag'bat yozuvi topilmadi",
        "ru": "Запись о поощрении не найдена",
        "en": "Incentive record not found",
    },
    "incentive_already_revoked": {
        "uz": "Bu rag'bat allaqachon bekor qilingan",
        "ru": "Это поощрение уже отменено",
        "en": "This incentive has already been revoked",
    },
    "report_not_found": {
        "uz": "Hisobot topilmadi",
        "ru": "Отчёт не найден",
        "en": "Report not found",
    },
    "report_not_ready": {
        "uz": "Hisobot hali tayyor emas",
        "ru": "Отчёт ещё не готов",
        "en": "Report is not ready yet",
    },
    "report_bad_department": {
        "uz": "Tanlangan fakultet yoki kafedra topilmadi",
        "ru": "Выбранный факультет или кафедра не найдены",
        "en": "The selected faculty or department was not found",
    },
    "export_not_found": {
        "uz": "Eksport topilmadi",
        "ru": "Экспорт не найден",
        "en": "Export not found",
    },
    "export_not_ready": {
        "uz": "Eksport hali tayyor emas",
        "ru": "Экспорт ещё не готов",
        "en": "Export is not ready yet",
    },
    "bonus_not_approved": {
        "uz": "Avval shu o'quv yili ustamasi tasdiqlanishi kerak («Ustama» bo'limi)",
        "ru": "Сначала нужно утвердить надбавки за этот учебный год (раздел «Надбавки»)",
        "en": "Approve this academic year's bonuses first (Bonuses tab)",
    },
    "rate_limit_exceeded": {
        "uz": "Urinishlar soni ko'p. Iltimos, birozdan so'ng qayta urinib ko'ring",
        "ru": "Слишком много попыток. Пожалуйста, попробуйте позже",
        "en": "Too many attempts. Please try again later",
    },
    "account_locked": {
        "uz": "Urinishlar ko'p bo'lgani uchun hisob vaqtincha bloklandi. 15 daqiqadan keyin qayta urinib ko'ring",
        "ru": "Учётная запись временно заблокирована из-за многократных попыток. Повторите через 15 минут",
        "en": "Account temporarily locked after repeated attempts. Try again in 15 minutes",
    },
    "totp_invalid": {
        "uz": "Tasdiqlash kodi noto'g'ri yoki eskirgan",
        "ru": "Код подтверждения неверен или устарел",
        "en": "The verification code is wrong or expired",
    },
    "challenge_expired": {
        "uz": "Kirish vaqti tugadi, qaytadan boshlang",
        "ru": "Время входа истекло, начните заново",
        "en": "Sign-in timed out, start again",
    },
    "totp_already_enabled": {
        "uz": "Ikki bosqichli kirish allaqachon yoqilgan",
        "ru": "Двухэтапный вход уже включён",
        "en": "Two-step sign-in is already on",
    },
    "totp_not_started": {
        "uz": "Avval ikki bosqichli kirishni sozlang",
        "ru": "Сначала настройте двухэтапный вход",
        "en": "Set up two-step sign-in first",
    },
    "totp_mandatory": {
        "uz": "Administrator hisobida ikki bosqichli kirish majburiy",
        "ru": "Для администратора двухэтапный вход обязателен",
        "en": "Two-step sign-in is mandatory for administrators",
    },
    "totp_setup_required": {
        "uz": "Davom etish uchun ikki bosqichli kirishni yoqing",
        "ru": "Чтобы продолжить, включите двухэтапный вход",
        "en": "Turn on two-step sign-in to continue",
    },
    "password_change_required": {
        "uz": "Davom etish uchun vaqtinchalik parolni almashtiring",
        "ru": "Чтобы продолжить, смените временный пароль",
        "en": "Change your temporary password to continue",
    },
    "password_too_short": {
        "uz": "Parol kamida 12 belgidan iborat bo'lsin",
        "ru": "Пароль должен содержать не менее 12 символов",
        "en": "Use at least 12 characters",
    },
    "password_too_simple": {
        "uz": "Parolda katta va kichik harf, raqam yoki belgidan kamida uch turi bo'lsin",
        "ru": "Используйте минимум три вида символов: заглавные, строчные, цифры, знаки",
        "en": "Mix at least three of: uppercase, lowercase, digits, symbols",
    },
    "password_contains_identity": {
        "uz": "Parolda ism yoki email qatnashmasin",
        "ru": "Пароль не должен содержать имя или email",
        "en": "The password must not contain your name or email",
    },
    "password_same_as_old": {
        "uz": "Yangi parol avvalgisidan farq qilsin",
        "ru": "Новый пароль должен отличаться от прежнего",
        "en": "The new password must differ from the old one",
    },
    "hemis_account_no_password": {
        "uz": "Bu xodim HEMIS orqali kiradi, tizimda paroli yo'q",
        "ru": "Сотрудник входит через HEMIS, пароля в системе нет",
        "en": "This person signs in with HEMIS and has no password here",
    },
    "bad_origin": {
        "uz": "So'rov boshqa saytdan yuborilgan, rad etildi",
        "ru": "Запрос отправлен с другого сайта и отклонён",
        "en": "Request came from another site and was refused",
    },
    "file_type_not_allowed": {
        "uz": "Faqat PDF, rasm (JPG, PNG, WEBP) yoki DOCX, XLSX, PPTX fayl yuklash mumkin",
        "ru": "Можно загрузить только PDF, изображение (JPG, PNG, WEBP) или DOCX, XLSX, PPTX",
        "en": "Only PDF, images (JPG, PNG, WEBP) or DOCX, XLSX, PPTX files are accepted",
    },
    "file_too_large": {
        "uz": "Fayl hajmi ruxsat etilganidan katta",
        "ru": "Файл больше допустимого размера",
        "en": "The file is larger than allowed",
    },
    "file_content_mismatch": {
        "uz": "«{name}» ochilmadi: fayl buzilgan yoki ichidagi ma'lumot kengaytmasiga mos emas",
        "ru": "«{name}» не открывается: файл повреждён или не соответствует расширению",
        "en": "“{name}” cannot be opened: it is damaged or does not match its extension",
    },
    "too_many_files": {
        "uz": "Bitta arizaga ko'pi bilan 10 ta fayl biriktiriladi",
        "ru": "К одной заявке можно приложить не более 10 файлов",
        "en": "Attach at most 10 files to one submission",
    },
    "no_kpi_template": {
        "uz": "Sizga KPI jadvali biriktirilmagan. Lavozimingiz HEMIS'da to'g'ri ekanini tekshiring",
        "ru": "Вам не назначена таблица KPI. Проверьте должность в HEMIS",
        "en": "No KPI table is assigned to you. Check your position in HEMIS",
    },
    "sub_item_required": {
        "uz": "Band ichidagi aniq bandchani tanlang",
        "ru": "Выберите конкретный подпункт",
        "en": "Choose the specific sub-item",
    },
    "ariza_title_required": {
        "uz": "Ish nomini kiriting (3-500 belgi)",
        "ru": "Укажите название работы (3-500 символов)",
        "en": "Enter the title of the work (3-500 characters)",
    },
    "comment_required": {
        "uz": "Izoh yozing (kamida 3 belgi)",
        "ru": "Напишите комментарий (минимум 3 символа)",
        "en": "Write a comment (at least 3 characters)",
    },
    "link_invalid": {
        "uz": "Havola http:// yoki https:// bilan boshlansin",
        "ru": "Ссылка должна начинаться с http:// или https://",
        "en": "The link must start with http:// or https://",
    },
    "authors_count_invalid": {
        "uz": "Mualliflar soni noto'g'ri",
        "ru": "Неверное число авторов",
        "en": "The number of authors is not valid",
    },
    "ariza_not_submitted": {
        "uz": "Bu arizaga xulosa berib bo'lingan",
        "ru": "По этой заявке уже дано заключение",
        "en": "This submission has already been reviewed",
    },
    "ariza_not_verified": {
        "uz": "Faqat mas'ul xulosasidan o'tgan arizaga ball qo'yiladi",
        "ru": "Баллы ставятся только после положительного заключения",
        "en": "Only submissions passed by the reviewer can be scored",
    },
    "ariza_not_returned": {
        "uz": "Faqat qaytarilgan ariza qayta topshiriladi",
        "ru": "Повторно подаётся только возвращённая заявка",
        "en": "Only a returned submission can be resubmitted",
    },
    "ariza_already_reviewed": {
        "uz": "Xulosa berilgan arizani qaytarib olib bo'lmaydi",
        "ru": "Нельзя отозвать заявку после заключения",
        "en": "A reviewed submission cannot be withdrawn",
    },
    "ariza_has_pending_act": {
        "uz": "Bu bo'yicha akt ko'rib chiqilmoqda, qarorini kuting",
        "ru": "По этому пункту рассматривается акт, дождитесь решения",
        "en": "A correction act is pending for this item",
    },
    "own_ariza_forbidden": {
        "uz": "O'z arizangizni o'zingiz tekshira olmaysiz",
        "ru": "Нельзя проверять собственную заявку",
        "en": "You cannot review your own submission",
    },
    "own_result_forbidden": {
        "uz": "O'z natijangizni o'zingiz tasdiqlay olmaysiz",
        "ru": "Нельзя утверждать собственный результат",
        "en": "You cannot approve your own result",
    },
    "result_year_not_ended": {
        "uz": "Natijalar o'quv yili yakunida tasdiqlanadi: {date} dan boshlab",
        "ru": "Результаты утверждаются в конце учебного года: с {date}",
        "en": "Results are approved at the end of the academic year, from {date}",
    },
    "result_has_unfinished": {
        "uz": "Ko'rib chiqilmagan hujjatlar bor: {n} ta. Avval ular baholanishi yoki qaytarilishi kerak",
        "ru": "Есть нерассмотренные документы: {n}. Сначала их нужно оценить или вернуть",
        "en": "Documents still under review: {n}. They must be scored or returned first",
    },
    "result_waits_leaders": {
        "uz": "Rahbar tavsiyasi hali to'liq emas. Ball qo'ymaganlar: {names}",
        "ru": "Рекомендации руководства ещё не полны. Не выставили балл: {names}",
        "en": "Leader recommendations are incomplete. Still missing: {names}",
    },
    "slot_rector": {"uz": "rektor", "ru": "ректор", "en": "rector"},
    "slot_prorektor_birinchi": {"uz": "birinchi prorektor", "ru": "первый проректор", "en": "first vice-rector"},
    "slot_prorektor_oquv": {"uz": "o'quv ishlari prorektori", "ru": "проректор по учебной работе", "en": "vice-rector for academic affairs"},
    "slot_prorektor_xalqaro": {"uz": "xalqaro hamkorlik prorektori", "ru": "проректор по международному сотрудничеству", "en": "vice-rector for international affairs"},
    "bonus_nothing": {
        "uz": "Tasdiqlanadigan ustama yo'q: natijalar tasdiqlanmagan yoki ustama fondi belgilanmagan",
        "ru": "Нет надбавок к утверждению: результаты не утверждены или фонд не задан",
        "en": "No bonuses to approve: results are not approved or no bonus fund is set",
    },
    "result_already_approved": {
        "uz": "Yillik natija tasdiqlangan. O'zgartirish faqat akt orqali",
        "ru": "Годовой результат утверждён. Изменения только через акт",
        "en": "The yearly result is approved. Changes need a correction act",
    },
    "scoring_closed": {
        "uz": "Bu band bo'yicha maksimal ball to'plangan, baholash yopilgan",
        "ru": "По этому пункту набран максимум, оценивание закрыто",
        "en": "The maximum for this item is reached, scoring is closed",
    },
    "act_target_required": {
        "uz": "Akt qaysi amal bo'yicha ekanini ko'rsating",
        "ru": "Укажите, по какому действию составляется акт",
        "en": "Say which action the act is about",
    },
    "act_nothing_to_undo": {
        "uz": "Bu arizada qaytariladigan amal yo'q",
        "ru": "В этой заявке нечего отменять",
        "en": "There is nothing to undo on this submission",
    },
    "act_not_found": {
        "uz": "Akt topilmadi",
        "ru": "Акт не найден",
        "en": "Act not found",
    },
    "act_already_decided": {
        "uz": "Bu akt bo'yicha qaror qabul qilingan",
        "ru": "По этому акту решение уже принято",
        "en": "This act has already been decided",
    },
    "act_self_decision": {
        "uz": "O'zingiz tuzgan yoki o'zingizga tegishli aktni boshqa administrator hal qiladi",
        "ru": "Акт, составленный вами или касающийся вас, решает другой администратор",
        "en": "Another administrator must decide an act you filed or that concerns you",
    },
    "act_stale": {
        "uz": "Akt tuzilgandan keyin holat o'zgargan, uni rad eting",
        "ru": "После составления акта состояние изменилось, отклоните его",
        "en": "The item changed after the act was filed, reject the act",
    },
    "recommendation_not_found": {
        "uz": "Tavsiya balli topilmadi",
        "ru": "Рекомендательный балл не найден",
        "en": "Recommendation not found",
    },
    "recommendation_exists": {
        "uz": "Bu o'qituvchiga ball qo'yilgan. O'zgartirish uchun akt tuzing",
        "ru": "Балл уже выставлен. Для изменения составьте акт",
        "en": "A score is already given. File an act to change it",
    },
    "recommendation_window_closed": {
        "uz": "Tavsiya bali yil yakunida, belgilangan muddatda qo'yiladi",
        "ru": "Рекомендательные баллы ставятся в конце года в установленный срок",
        "en": "Recommendations are given at year end, within the set dates",
    },
    "responsible_role_conflict": {
        "uz": "Ball qo'yadigan, tasdiqlaydigan xodim yoki rektor yo'nalish mas'uli bo'la olmaydi",
        "ru": "Тот, кто ставит баллы или утверждает, и ректор не могут быть ответственными",
        "en": "Those who score or approve, and the rector, cannot be reviewers",
    },
    "sub_items_only_bonus": {
        "uz": "Bandchalar faqat rahbariyat ballarida bo'ladi; boshqa bandlarda a, b, c... tavsiya sifatida yoziladi",
        "ru": "Подпункты возможны только в баллах руководства; в остальных пунктах a, b, c... пишутся как рекомендации",
        "en": "Sub-items exist only in the leadership points; elsewhere a, b, c... are written as hints",
    },
    "sub_items_below_indicator": {
        "uz": "Bandchalar yig'indisi band balidan kam bo'lmasin",
        "ru": "Сумма подпунктов не должна быть меньше балла пункта",
        "en": "Sub-items must add up to at least the item maximum",
    },
    "kpi_template_archived": {
        "uz": "Arxivdagi jadvalni tahrirlab bo'lmaydi",
        "ru": "Архивную таблицу нельзя изменить",
        "en": "An archived table cannot be edited",
    },
    "correction_plan_stage_order": {
        "uz": "Bosqichlar tartibi: individual reja, yuklamani qisqartirish, ikki marta ogohlantirish, keyin shartnomani bekor qilish",
        "ru": "Порядок этапов: индивидуальный план, сокращение нагрузки, два предупреждения, затем расторжение договора",
        "en": "Stages go in order: individual plan, load reduction, two warnings, then termination",
    },
}


def get_locale(request: Request) -> str:
    header = request.headers.get("accept-language", "")
    primary = header.split(",")[0].split("-")[0].strip().lower()
    return primary if primary in SUPPORTED_LOCALES else DEFAULT_LOCALE


def t(key: str, locale: str, **values: object) -> str:
    translations = MESSAGES[key]
    text = translations.get(locale, translations[DEFAULT_LOCALE])
    return text.format(**values) if values else text
