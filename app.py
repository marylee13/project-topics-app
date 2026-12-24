import io
import streamlit as st
from outline_templates import TEMPLATE_NAMES, classify_topic, get_outline
import gamification as game
from docx import Document
from docx.shared import Cm, Pt
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_CELL_VERTICAL_ALIGNMENT
from logic import (
    init_sheets, get_topics, get_topics_cached, get_student_booking, book_topic, unbook_topic,
    delete_topic, update_topic, add_topic, add_topics_bulk,
    get_materials, add_material, add_material_by_link, delete_material,
    submit_work, get_submissions, update_submission_status, get_student_submissions,
    get_action_log, topics_to_csv, submissions_to_csv, TEACHER_PASSWORD, log_action,
    add_question, get_questions, answer_question, mark_question_status,
    add_announcement, get_announcements, update_announcement, set_announcement_active, delete_announcement,
    get_student_achievements, get_badge_progress, get_student_points, BADGES,
    get_student_level, get_next_steps, teacher_award_badge, LEVELS,
    PROJECT_ROADMAP_STEPS, get_project_progress, set_project_step,
    get_project_intro, save_project_intro,
    get_topic_template_overrides, set_topic_template_override,
)

CLASSES = ["8А", "8Б", "8В", "8Г", "8Д", "8Е"]

PRODUCT_TIPS = {
    "презентация": "8–12 слайдов, крупный шрифт, один тезис на слайд, вывод и источники.",
    "буклет": "2–3 складки, заголовок, 3–5 блоков фактов, вывод «что делать».",
    "памятка": "1 страница: заголовок, 5–7 правил, чего избегать.",
    "инфографика": "Один лист: заголовок, 3–5 цифр/блоков, источник данных.",
    "гайд": "Цель → шаги 1–2–3 → ошибки → чек-лист.",
    "инструкция": "Шаги по порядку, предупреждения безопасности.",
    "карта": "Легенда, подписи, 3–5 пояснений, вывод.",
    "опрос": "5–10 вопросов, сколько ответило, графики, вывод.",
    "эксперимент": "Цель, ход, результат, вывод.",
    "видео": "30–90 сек, план, титры с выводом.",
    "аудио": "3–7 мин, план, вывод в конце.",
    "комикс": "6–8 кадров, одна идея, читаемый текст.",
    "сравнение": "Таблица А/Б, критерии, итог.",
    "чеклист": "Пункты да/нет и кратко почему важно.",
    "дневник": "Даты, 5–7 записей, итог.",
    "рекомендации": "Кому, 5–7 советов, предостережения.",
}

def product_tip(product: str) -> str:
    if not product:
        return ""
    p = product.lower()
    for key, tip in PRODUCT_TIPS.items():
        if key in p:
            return tip
    return "Укажите цель, для кого продукт, 3–5 фактов и понятный вывод."



def make_intro_outline_docx(student_name, student_class, booking, intro, outline):
    """Build an editable Word document containing the outline and saved introduction."""
    doc = Document()
    section = doc.sections[0]
    section.top_margin = Cm(2)
    section.bottom_margin = Cm(2)
    section.left_margin = Cm(3)
    section.right_margin = Cm(1.5)

    normal = doc.styles["Normal"]
    normal.font.name = "Times New Roman"
    normal.font.size = Pt(14)
    normal.paragraph_format.line_spacing = 1.5
    normal.paragraph_format.first_line_indent = Cm(1.25)

    title = doc.add_paragraph()
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    title.paragraph_format.first_line_indent = Cm(0)
    run = title.add_run(str(booking.get("title") or "Проект"))
    run.bold = True
    run.font.name = "Times New Roman"
    run.font.size = Pt(16)

    for label, value in (("Ученик(ца)", student_name), ("Класс", student_class), ("Предмет", booking.get("subject", ""))):
        p = doc.add_paragraph()
        p.paragraph_format.first_line_indent = Cm(0)
        p.add_run(label + ": ").bold = True
        p.add_run(str(value or ""))

    doc.add_page_break()
    heading = doc.add_paragraph()
    heading.alignment = WD_ALIGN_PARAGRAPH.CENTER
    heading.paragraph_format.first_line_indent = Cm(0)
    r = heading.add_run("СОДЕРЖАНИЕ")
    r.bold = True
    r.font.size = Pt(16)

    for line in outline:
        p = doc.add_paragraph()
        p.paragraph_format.first_line_indent = Cm(0)
        p.paragraph_format.left_indent = Cm(1 if line.startswith(("1.", "2.")) else 0)
        p.add_run(str(line))

    doc.add_page_break()
    heading = doc.add_paragraph()
    heading.alignment = WD_ALIGN_PARAGRAPH.CENTER
    heading.paragraph_format.first_line_indent = Cm(0)
    r = heading.add_run("ВВЕДЕНИЕ")
    r.bold = True
    r.font.size = Pt(16)

    intro_sections = [
        ("Актуальность проекта", intro.get("relevance", "")),
        ("Практическая значимость", intro.get("practical_value", "")),
        ("Объект исследования", intro.get("object", "")),
        ("Предмет исследования", intro.get("subject", "")),
        ("Цель проекта", intro.get("goal", "")),
        ("Задачи проекта", intro.get("tasks", "")),
        ("Методы исследования", intro.get("methods", "")),
    ]
    for label, value in intro_sections:
        p = doc.add_paragraph()
        p.paragraph_format.first_line_indent = Cm(0)
        r = p.add_run(label)
        r.bold = True
        if value:
            for paragraph_text in str(value).splitlines():
                p = doc.add_paragraph(paragraph_text)

    output = io.BytesIO()
    doc.save(output)
    output.seek(0)
    return output.getvalue()

def _book(topic, student_name, student_class=""):
    try:
        return book_topic(topic["id"], student_name, sheet_row=topic.get("sheet_row"), expected_title=topic.get("title") or "", student_class=student_class or st.session_state.get("student_class", ""))
    except TypeError:
        return book_topic(topic["id"], student_name)

def _unbook(topic):
    try:
        return unbook_topic(topic["id"], sheet_row=topic.get("sheet_row"), expected_title=topic.get("title") or "")
    except TypeError:
        r = unbook_topic(topic["id"])
        return r if isinstance(r, tuple) else (True, "Бронь снята")

st.set_page_config(page_title="Темы проектов", page_icon="📚", layout="wide")

if "gcp_service_account" not in st.secrets or "SPREADSHEET_ID" not in st.secrets or "DRIVE_FOLDER_ID" not in st.secrets:
    st.error("Не настроены Google Secrets. См. README.")
    st.stop()

try:
    init_sheets()
except Exception as e:
    err = str(e)
    if "429" in err or "Quota" in err:
        st.warning("⏳ Лимит Google API. Подождите 1–2 минуты и обновите страницу один раз.")
        st.stop()
    raise

st.sidebar.title("📚 Темы проектов")
role = st.sidebar.radio("Кто вы?", ["Ученик", "Учитель"])

if role == "Ученик":
    st.title("Бронирование темы проекта")

    col_a, col_b = st.columns(2)
    with col_a:
        student_name = st.text_input("Ваше ФИО (обязательно)", key="student_name")
    with col_b:
        student_class = st.selectbox("Класс", CLASSES, key="student_class")

    booking = get_student_booking(student_name) if student_name else None
    if student_name and booking:
        st.success(
            f"### ✅ Моя тема\n**{booking['title']}**\n\n"
            f"Предмет: {booking['subject']}"
            + (f" · Продукт: {booking['product']}" if booking.get("product") else "")
            + (f" · Дедлайн: **{booking['deadline']}**" if booking.get("deadline") else "")
        )
        if booking.get("product"):
            tip = product_tip(booking["product"])
            if tip:
                st.info(f"**Как оформить «{booking['product']}»:** {tip}")
    elif student_name:
        st.info("Тема ещё не выбрана — вкладка «Выбрать тему».")
    else:
        st.caption("Введите ФИО — здесь появится ваша тема на всех вкладках.")

    with st.expander("ℹ️ Как пользоваться", expanded=False):
        st.markdown("""
1. ФИО и класс → забронируйте одну тему (🟢 свободно, 🔴 занята).
2. Сдайте файл (можно пересдать — старая версия сохранится).
3. В кабинете — статус, **уровень и достижения**.
4. Вопрос учителю — вкладка «Вопрос учителю».
        """)

    materials = get_materials()
    if materials:
        st.subheader("📎 Материалы от учителя")
        for m in materials:
            with st.expander(f"📄 {m['title']}", expanded=False):
                if m.get("description"):
                    st.write(m["description"])
                if m.get("filename"):
                    st.caption(m["filename"])
                if m.get("drive_link"):
                    st.markdown(f"[⬇️ Открыть / скачать]({m['drive_link']})")

    tab1, tab2, tab3, tab4 = st.tabs(["1. Выбрать тему", "2. Сдать работу", "3. Мой кабинет", "4. Вопрос учителю"])

    with tab1:
        st.subheader("🟢 Свободные темы")
        st.caption("Здесь отображаются только темы, которые ещё никто не забронировал. Темы общие для 8А–8Е.")
        col_s, col_r = st.columns([4, 1])
        with col_s:
            search_q = st.text_input("Поиск", placeholder="тема или предмет")
        with col_r:
            st.write(""); st.write("")
            if st.button("🔄 Обновить", key="refresh_topics"):
                get_topics_cached.clear(); st.rerun()
        all_for_count = get_topics_cached()
        free_count = sum(1 for t in all_for_count if t["is_booked"] != 1)
        st.caption(f"Всего свободных тем: **{free_count}**")
        sort_mode = st.selectbox(
            "Показывать темы",
            ["По предмету", "По алфавиту"],
            key="student_topic_sort",
        )
        topics = get_topics(only_free=True, search=search_q.strip() or None)
        if not topics:
            st.info("Свободных тем по этому запросу нет.")
        else:
            if sort_mode == "По алфавиту":
                display_groups = [("Все темы (А–Я)", sorted(
                    topics, key=lambda t: str(t.get("title") or "").casefold()
                ))]
            else:
                subjects = {}
                for t in topics:
                    subjects.setdefault(t["subject"] or "Без предмета", []).append(t)
                display_groups = [
                    (subj, sorted(items, key=lambda t: str(t.get("title") or "").casefold()))
                    for subj, items in sorted(subjects.items(), key=lambda pair: pair[0].casefold())
                ]

            for subj, items in display_groups:
                heading = subj if sort_mode == "По алфавиту" else f"📌 {subj}"
                with st.expander(f"{heading} ({len(items)})", expanded=True):
                    for t in items:
                        mark = "🟢"
                        c1, c2 = st.columns([4, 1])
                        with c1:
                            st.markdown(f"{mark} **{t['title']}**")
                            extra = [t.get("subject") or "Без предмета"]
                            if t.get("product"): extra.append(f"Продукт: {t['product']}")
                            if t.get("deadline"): extra.append(f"Дедлайн: {t['deadline']}")
                            st.caption(" | ".join(extra))
                            detail_parts = [
                                ("Описание", t.get("description")), ("Цель", t.get("goal")),
                                ("Ожидаемый результат", t.get("expected_result")),
                                ("Рекомендации", t.get("recommendations")), ("Критерии оценки", t.get("criteria")),
                            ]
                            if any(value for _, value in detail_parts):
                                with st.container():
                                    for label, value in detail_parts:
                                        if value:
                                            st.markdown(f"**{label}:** {value}")
                        with c2:
                            if st.button("Забронировать", key=f"book_r{t.get('sheet_row', t['id'])}"):
                                if not student_name:
                                    st.warning("Сначала введите ФИО")
                                else:
                                    ok, msg = _book(t, student_name, student_class)
                                    if ok: st.success(msg); st.rerun()
                                    else: st.error(msg)


        # Booked topics are shown below the free list for transparency.
        booked_topics = [
            t for t in get_topics(search=search_q.strip() or None)
            if t.get("is_booked") == 1
        ]
        st.divider()
        st.subheader("🔴 Уже забронированные темы")
        st.caption("Эти темы уже выбраны другими учениками. Здесь видно, кто их забронировал.")
        st.caption(f"Всего забронировано тем: **{len(booked_topics)}**")
        if not booked_topics:
            st.info("Пока никто не забронировал темы.")
        else:
            if sort_mode == "По алфавиту":
                booked_groups = [("Все темы (А–Я)", sorted(
                    booked_topics, key=lambda t: str(t.get("title") or "").casefold()
                ))]
            else:
                booked_subjects = {}
                for t in booked_topics:
                    booked_subjects.setdefault(t.get("subject") or "Без предмета", []).append(t)
                booked_groups = [
                    (subj, sorted(items, key=lambda t: str(t.get("title") or "").casefold()))
                    for subj, items in sorted(booked_subjects.items(), key=lambda pair: pair[0].casefold())
                ]

            for subj, items in booked_groups:
                heading = subj if sort_mode == "По алфавиту" else f"📌 {subj}"
                with st.expander(f"{heading} ({len(items)})", expanded=False):
                    for t in items:
                        st.markdown(f"🔴 **{t['title']}**")
                        extra = [t.get("subject") or "Без предмета"]
                        if t.get("grade"):
                            extra.append(f"Класс: {t['grade']}")
                        if t.get("booked_by"):
                            extra.append(f"Забронировал(а): **{t['booked_by']}**")
                        else:
                            extra.append("Кто забронировал: имя не указано")
                        if t.get("product"):
                            extra.append(f"Продукт: {t['product']}")
                        st.caption(" | ".join(extra))

    with tab2:
        st.subheader("Отправка работы")
        name = st.session_state.get("student_name", "")
        cls = st.session_state.get("student_class", "")
        if not name:
            st.warning("Введите ФИО вверху страницы.")
        else:
            booking = get_student_booking(name)
            if not booking:
                st.info("Сначала забронируйте тему.")
            else:
                st.write(f"Тема: **{booking['title']}**")
                existing = [s for s in get_student_submissions(name) if s["topic_id"] == booking["id"]]
                if existing:
                    st.warning("Можно **пересдать** — предыдущий файл сохранится.")
                    cur = existing[0]
                    st.caption(f"Статус: **{cur['status']}** · {cur['filename']}")
                    if cur.get("drive_link"):
                        st.markdown(f"[Текущий файл]({cur['drive_link']})")
                uploaded = st.file_uploader("Файл", type=["pdf", "docx", "doc", "pptx", "ppt", "zip", "rar", "jpg", "png"])
                label = "Пересдать работу" if existing else "Отправить на проверку"
                if st.button(label, type="primary"):
                    ok, msg = submit_work(booking["id"], name, cls, uploaded)
                    if ok: st.success(msg); st.rerun()
                    else: st.error(msg)

    with tab3:
        st.subheader("Мой кабинет")
        name = st.session_state.get("student_name", "")
        if not name:
            st.warning("Введите ФИО вверху страницы.")
        else:
            booking = get_student_booking(name)
            if booking:
                st.markdown(f"#### {booking['title']}")
                st.caption(booking["subject"] + (f" · {booking['product']}" if booking.get("product") else ""))
            else:
                st.info("Тема не выбрана.")

            if booking:
                try:
                    template_overrides = get_topic_template_overrides()
                except Exception:
                    template_overrides = {}
                topic_key = str(booking.get("id", ""))
                selected_template = template_overrides.get(topic_key, classify_topic(booking))
                with st.expander("📑 Подсказка: пример оглавления для моей темы", expanded=False):
                    st.caption("Это готовый каркас оглавления. Его можно адаптировать под вашу тему и фактически выполненную работу.")
                    for outline_line in get_outline(booking, selected_template):
                        st.write(outline_line)

                st.markdown("#### ✍️ Введение проекта")
                st.caption("Заполните основные пункты введения. Подсказки помогут сформулировать мысли самостоятельно. Черновик сохраняется в вашем кабинете и его можно редактировать.")
                intro = get_project_intro(name, booking["id"])
                with st.form(f"project_intro_form_{booking['id']}"):
                    st.markdown("**1. Актуальность проекта**")
                    st.caption("Здесь нужно объяснить, почему выбранная тема важна и почему ею стоит заниматься. Опишите проблему, которая существует сейчас, кому она мешает и почему её необходимо решить.\n\nПример: «Актуальность проекта обусловлена тем, что каждый год в школе теряется большое количество вещей. Ученикам бывает сложно найти потерянные вещи и вернуть их владельцам. Поэтому создание удобного онлайн-сервиса для возврата потерянных вещей является своевременным и полезным решением».")
                    relevance = st.text_area(
                        "Актуальность",
                        value=intro.get("relevance", ""),
                        placeholder="Актуальность проекта обусловлена тем, что ... Поэтому решение данной проблемы является важным, поскольку ...",
                        height=110,
                        label_visibility="collapsed",
                    )
                    st.markdown("**2. Практическая значимость**")
                    st.caption("Объясните, где можно применить результат вашей работы, кому он будет полезен и какую задачу поможет решить. Важно показать не просто интерес к теме, а конкретную пользу готового продукта или исследования.\n\nПример: «Практическая значимость исследования заключается в том, что созданный сайт может быть использован в учебных заведениях для организации поиска потерянных вещей и их возврата владельцам».")
                    practical_value = st.text_area(
                        "Практическая значимость",
                        value=intro.get("practical_value", ""),
                        placeholder="Практическая значимость исследования заключается в том, что полученный результат может быть использован ...",
                        height=110,
                        label_visibility="collapsed",
                    )
                    st.markdown("**3. Объект исследования**")
                    st.caption("Объект — это широкая область, явление, процесс или технология, в рамках которой выполняется работа. Ответьте на вопрос: что в целом вы изучаете или исследуете? Объект не должен быть слишком узким — конкретная разработка или отдельная особенность обычно относится к предмету.\n\nПример: «Объектом исследования является сайт как технология информационной среды».")
                    object_value = st.text_area(
                        "Объект",
                        value=intro.get("object", ""),
                        placeholder="Объектом исследования является ... (широкая область или явление)",
                        height=80,
                        label_visibility="collapsed",
                    )
                    st.markdown("**4. Предмет исследования**")
                    st.caption("Предмет — это конкретная часть, свойство или особенность объекта, которую вы непосредственно изучаете или разрабатываете. Если объект отвечает на вопрос «что изучаем в целом?», то предмет — «какую именно сторону этого объекта рассматриваем?».\n\nПример: «Предмет исследования — сайт для учащихся — бюро находок для учащихся школы № 9».")
                    subject_value = st.text_area(
                        "Предмет",
                        value=intro.get("subject", ""),
                        placeholder="Предмет исследования — ... (конкретная сторона объекта)",
                        height=80,
                        label_visibility="collapsed",
                    )
                    st.markdown("**5. Цель проекта**")
                    st.caption("Цель — это главный результат, которого вы хотите достичь к концу проекта. Она должна соответствовать теме и быть конкретной. Формулируйте цель одним предложением: что именно вы хотите создать, выяснить, изучить или разработать.\n\nПример: «Цель данной работы — создание сайта бюро находок, который поможет учащимся школы находить потерянные вещи и возвращать их владельцам».")
                    goal_value = st.text_area(
                        "Цель",
                        value=intro.get("goal", ""),
                        placeholder="Цель данной работы — создание / разработка / изучение ... (укажите конкретный результат)",
                        height=90,
                        label_visibility="collapsed",
                    )
                    st.markdown("**6. Задачи проекта**")
                    st.caption("Задачи — это последовательные шаги, которые необходимо выполнить для достижения цели. Обычно сначала изучают теорию и основные понятия, затем выбирают способ решения проблемы, выполняют практическую часть, проверяют результат и при необходимости его улучшают. Начинайте каждую задачу с глагола: определить, изучить, выбрать, разработать, создать, провести, протестировать, усовершенствовать.\n\nПример: «Данная цель предполагает решение следующих задач: 1) определить понятие сайта; 2) изучить особенности создания сайтов; 3) выбрать платформу для разработки; 4) разработать алгоритм работы, архитектуру и дизайн; 5) создать, запустить и протестировать сайт; 6) провести работу по усовершенствованию сайта».")
                    tasks_value = st.text_area(
                        "Задачи",
                        value=intro.get("tasks", ""),
                        placeholder="Данная цель предполагает решение следующих задач:\n1) определить ...\n2) изучить ...\n3) выбрать ...\n4) разработать ...\n5) создать и протестировать ...\n6) усовершенствовать ...",
                        height=150,
                        label_visibility="collapsed",
                    )
                    st.markdown("**7. Методы исследования**")
                    st.caption("Методы исследования — это способы, с помощью которых вы изучаете тему, собираете информацию, выполняете практическую часть и проверяете результат. Выбирайте только те методы, которые действительно использовали или планируете использовать. Например: анализ источников, сравнение, наблюдение, опрос, анкетирование, эксперимент, моделирование, тестирование.\n\nПример: «В данном исследовании были использованы методы анализа и синтеза, а также методы тестирования и моделирования».")
                    methods_value = st.text_area(
                        "Методы",
                        value=intro.get("methods", ""),
                        placeholder="В работе были (будут) использованы следующие методы: анализ ..., сравнение ..., тестирование ...",
                        height=90,
                        label_visibility="collapsed",
                    )
                    if intro.get("updated_at"):
                        st.caption(f"Последнее сохранение: {intro['updated_at']}")
                    if st.form_submit_button("💾 Сохранить введение", type="primary"):
                        ok, message = save_project_intro(
                            name,
                            booking["id"],
                            {
                                "relevance": relevance,
                                "practical_value": practical_value,
                                "object": object_value,
                                "subject": subject_value,
                                "goal": goal_value,
                                "tasks": tasks_value,
                                "methods": methods_value,
                            },
                        )
                        if ok:
                            st.success(message)
                            st.rerun()
                        else:
                            st.error(message)
                required_intro_fields = ("relevance", "practical_value", "object", "subject", "goal", "tasks", "methods")
                if all(str(intro.get(field, "") or "").strip() for field in required_intro_fields):
                    docx_data = make_intro_outline_docx(
                        name,
                        st.session_state.get("student_class", ""),
                        booking,
                        intro,
                        get_outline(booking, selected_template),
                    )
                    safe_name = "".join(ch for ch in name if ch.isalnum() or ch in " _-").strip().replace(" ", "_")
                    st.download_button(
                        "📥 Скачать оглавление и введение (.docx)",
                        data=docx_data,
                        file_name=f"Оглавление_и_введение_{safe_name or 'ученик'}.docx",
                        mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                        key=f"download_intro_outline_{booking['id']}",
                        help="Скачайте редактируемый документ Word и при необходимости внесите в него изменения.",
                    )
                else:
                    st.info("Чтобы скачать документ, заполните и сохраните все семь пунктов введения.")

            else:
                st.info("Форма введения появится после выбора темы проекта.")

            st.markdown("#### 🏅 Уровень и достижения")
            lvl = get_student_level(name)
            progress = get_badge_progress(name)
            earned_n = sum(1 for p in progress if p["earned"])
            st.markdown(
                f"**{lvl['icon']} Уровень {lvl['level']}: {lvl['title']}** · "
                f"**{lvl['points']}** баллов · значков **{earned_n}/{len(progress)}**"
            )
            if lvl.get("next_level"):
                st.progress(lvl["progress_pct"] / 100.0)
                st.caption(
                    f"До уровня {lvl['next_level']} «{lvl['next_title']}» {lvl['next_icon']} — "
                    f"ещё **{lvl['points_to_next']}** баллов"
                )
            else:
                st.progress(1.0)
                st.caption("Максимальный уровень достигнут ⭐")

            steps = get_next_steps(name)
            if steps:
                st.markdown("**Что дальше:**")
                for s in steps:
                    st.caption(f"{s['icon']} {s['text']} _(+{s['points']})_)")

            for row_start in range(0, len(progress), 4):
                chunk = progress[row_start:row_start + 4]
                cols = st.columns(4)
                for i, p in enumerate(chunk):
                    with cols[i]:
                        if p["earned"]:
                            st.success(f"{p['icon']} **{p['title']}**\n+{p['points']}")
                            if p.get("earned_at"):
                                st.caption(p["earned_at"])
                        else:
                            st.info(f"⬜ {p['icon']} {p['title']}")

            st.markdown("#### 🧭 Маршрут проекта")
            if booking:
                saved_progress = get_project_progress(name, booking["id"])
                submissions_for_roadmap = get_student_submissions(name)
                has_submission = any(s["topic_id"] == booking["id"] for s in submissions_for_roadmap)
                roadmap = [
                    {"label": "Тема выбрана", "hint": "Тема уже забронирована", "done": True, "code": None},
                ] + [
                    {"label": label, "hint": hint, "done": bool(saved_progress.get(code, False)), "code": code}
                    for code, label, hint in PROJECT_ROADMAP_STEPS
                ] + [
                    {"label": "Работа отправлена", "hint": "Отправьте файл на проверку", "done": has_submission, "code": None},
                ]
                completed = 0
                for idx, step in enumerate(roadmap):
                    if step["code"] is None:
                        st.markdown(("✅ " if step["done"] else "⬜ ") + f"**{idx + 1}. {step['label']}**")
                        st.caption(step["hint"])
                    else:
                        checked = st.checkbox(
                            f"{idx + 1}. {step['label']}",
                            value=step["done"],
                            key=f"roadmap_{booking['id']}_{step['code']}",
                            help=step["hint"],
                        )
                        if checked != step["done"]:
                            ok, msg = set_project_step(name, booking["id"], step["code"], checked)
                            if ok:
                                st.rerun()
                            else:
                                st.error(msg)
                        st.caption(step["hint"])
                    if step["done"]:
                        completed += 1
                st.progress(completed / len(roadmap))
                st.caption(f"Выполнено этапов: {completed} из {len(roadmap)}")
            else:
                st.info("Маршрут появится после выбора темы.")

            class_progress = game.get_class_progress(st.session_state.get("student_class", ""))
            if class_progress["configured"]:
                st.markdown("#### 🤝 Командная цель класса")
                st.progress(class_progress["percent"] / 100)
                st.caption(f"{class_progress['selected_count']} из {class_progress['student_count']} учеников выбрали тему · {class_progress['percent']}%")
                if class_progress["awarded"]:
                    st.success("🏆 Ваш класс получил общий значок «Команда исследователей»!")

            st.markdown("#### 🏆 Рейтинг класса")
            class_board = game.get_class_leaderboard(st.session_state.get("student_class", ""))
            if class_board:
                for entry in class_board:
                    st.caption(f"{entry['rank']}. {entry['student_name']} — {entry['points']} баллов · {entry['badges']} значков")
            else:
                st.caption("Рейтинг появится, когда ученики начнут получать достижения.")

            st.markdown("#### 🔔 Последнее сообщение о проверке")
            latest_submissions = get_student_submissions(name)
            if latest_submissions:
                latest = latest_submissions[0]
                if latest["status"] == "принято":
                    st.success(f"Работа «{latest['title']}» принята учителем. Отличная работа!")
                elif latest["status"] == "на доработке":
                    st.warning(f"Работа «{latest['title']}» возвращена на доработку. {latest.get('teacher_comment') or 'Откройте историю ниже, чтобы посмотреть замечания.'}")
                elif latest["status"] == "на проверке":
                    st.info(f"Работа «{latest['title']}» ожидает проверки учителем.")
            else:
                st.caption("После отправки работы здесь появится её статус.")
            st.markdown("#### Работы и история статусов")
            subs = get_student_submissions(name)
            if not subs:
                st.info("Работы ещё не сдавались.")
            else:
                for s in subs:
                    color = {"на проверке": "🔵", "на доработке": "🟠", "принято": "🟢"}.get(s["status"], "⚪")
                    with st.expander(f"{color} {s['title']} — {s['status']}", expanded=True):
                        st.write(f"Сдано: {s['submitted_at']} · Обновлено: {s['updated_at']}")
                        if s["teacher_comment"]:
                            st.info(f"Комментарий: {s['teacher_comment']}")
                        if s["drive_link"]:
                            st.markdown(f"[📂 Текущий файл]({s['drive_link']})")
                        if s["status"] == "принято":
                            cert = game.make_certificate_png(name, st.session_state.get("student_class", s.get("student_class", "")), s["title"], s.get("updated_at", ""))
                            st.download_button("🎓 Скачать сертификат проекта", data=cert, file_name="sertifikat_proekta.png", mime="image/png", key=f"cert_{s['id']}")
                        hist = (s.get("status_history") or "").strip()
                        if hist:
                            st.markdown("**История статусов**")
                            for line in hist.splitlines():
                                if line.strip():
                                    st.markdown(f"- {line.strip()}")
                        if s["status"] == "на доработке":
                            st.warning("Нужна доработка — вкладка «Сдать работу».")
            st.markdown("#### Вопросы учителю")
            my_qs = get_questions(student_name=name)
            if my_qs:
                for q in my_qs[:5]:
                    if q.get("answer"):
                        st.success(f"**В:** {q['question'][:80]}\n\n**О:** {q['answer']}")
                    else:
                        st.caption(f"⏳ {q['created_at']}: {q['question'][:80]}")
            else:
                st.caption("Вопросов пока нет.")

    with tab4:
        st.subheader("Вопрос учителю")
        name = st.session_state.get("student_name", "")
        cls = st.session_state.get("student_class", "")
        if not name:
            st.warning("Сначала введите ФИО вверху страницы.")
        else:
            booking = get_student_booking(name)
            default_topic = booking["title"] if booking else ""
            with st.form("ask_teacher", clear_on_submit=True):
                q_topic = st.text_input("Тема проекта (необязательно)", value=default_topic)
                q_text = st.text_area("Ваш вопрос", height=120)
                if st.form_submit_button("Отправить вопрос", type="primary"):
                    ok, msg = add_question(name, cls, q_text, q_topic)
                    if ok: st.success(msg); st.rerun()
                    else: st.error(msg)
            st.markdown("#### Мои вопросы")
            my_qs = get_questions(student_name=name)
            if not my_qs:
                st.info("Вы ещё не задавали вопросов.")
            else:
                for q in my_qs:
                    mark = "🟢" if q["status"] == "отвечен" else ("🟡" if q["status"] == "в работе" else "🔵")
                    preview = (q["question"][:60] + "…") if len(q["question"]) > 60 else q["question"]
                    with st.expander(f"{mark} {q['created_at']} — {preview}", expanded=(q["status"] == "отвечен")):
                        st.write(q["question"])
                        if q.get("answer"):
                            st.success(f"**Ответ учителя:** {q['answer']}")
                        else:
                            st.info("Ожидает ответа учителя.")

else:
    st.title("Панель учителя")
    if "teacher_logged_in" not in st.session_state:
        st.session_state.teacher_logged_in = False
    if not st.session_state.teacher_logged_in:
        pwd = st.text_input("Пароль учителя", type="password")
        if st.button("Войти"):
            if pwd == TEACHER_PASSWORD:
                st.session_state.teacher_logged_in = True
                st.rerun()
            else:
                st.error("Неверный пароль")
        st.stop()
    if st.sidebar.button("Выйти"):
        st.session_state.teacher_logged_in = False
        st.rerun()

    try:
        teacher_stats = game.get_teacher_stats()
    except Exception as e:
        teacher_stats = {
            "topics": 0, "booked_topics": 0, "students": 0, "submissions": 0,
            "accepted": 0, "revision": 0, "pending": 0, "error": str(e),
        }
    st.subheader("📊 Сводка по проектам")
    if teacher_stats.get("error"):
        err = teacher_stats["error"]
        if "429" in err or "Quota" in err:
            st.warning("⏳ Лимит Google API. Подождите 1–2 минуты и обновите страницу один раз. Сводка временно недоступна.")
        else:
            st.warning(f"Не удалось загрузить сводку (Google Sheets). Подождите минуту и обновите. Подробности: {err[:180]}")
    else:
        stat_cols = st.columns(5)
        for col, label, value in zip(stat_cols, ["Темы", "Брони", "Ученики", "Работы", "Принято"], [teacher_stats["topics"], teacher_stats["booked_topics"], teacher_stats["students"], teacher_stats["submissions"], teacher_stats["accepted"]]):
            col.metric(label, value)
        extra_dashboard = (
            f" · Без выбранной темы (по численности классов): {teacher_stats['students_without_topic']}"
            if teacher_stats.get("students_without_topic") is not None else ""
        )
        st.caption(
            f"На проверке: {teacher_stats['pending']} · На доработке: {teacher_stats['revision']} · "
            f"Забронировали, но ещё не сдали: {teacher_stats.get('booked_without_submission', 0)}"
            + extra_dashboard
        )

    tab_t1, tab_t2, tab_t3, tab_t4, tab_t5, tab_t6, tab_t7, tab_t8, tab_t9, tab_t10 = st.tabs([
        "Работы", "Темы", "Добавить темы", "Материалы", "Объявления", "Вопросы", "Значки", "Экспорт", "Лог", "Поиск",
    ])

    with tab_t1:
        st.subheader("Проверка работ")
        c1, c2 = st.columns(2)
        with c1:
            filter_status = st.selectbox("Статус", ["Все", "на проверке", "на доработке", "принято"])
        with c2:
            sub_search = st.text_input("Поиск", key="sub_search")
        try:
            subs = get_submissions(search=sub_search or None) if filter_status == "Все" else get_submissions(status=filter_status, search=sub_search or None)
        except Exception as e:
            st.warning(f"Не удалось загрузить работы: {str(e)[:180]}")
            subs = []
        if not subs:
            st.info("Нет работ.")
        else:
            for s in subs:
                with st.expander(f"{s['student_name']} ({s['student_class']}) — {s['title']} [{s['status']}]"):
                    if s["drive_link"]:
                        st.markdown(f"[📥 Открыть]({s['drive_link']})")
                    comment = st.text_area("Комментарий", value=s["teacher_comment"] or "", key=f"comm_{s['id']}")
                    b1, b2, b3 = st.columns(3)
                    with b1:
                        if st.button("✅ Принять", key=f"acc_{s['id']}"):
                            update_submission_status(s["id"], "принято", comment); st.rerun()
                    with b2:
                        if st.button("🔄 На доработку", key=f"rev_{s['id']}"):
                            update_submission_status(s["id"], "на доработке", comment); st.rerun()
                    with b3:
                        if st.button("🔵 На проверку", key=f"pend_{s['id']}"):
                            update_submission_status(s["id"], "на проверке", comment); st.rerun()

    with tab_t2:
        st.subheader("🔓 Снять бронь")
        if st.button("🔄 Обновить брони", key="refresh_booked"):
            get_topics_cached.clear(); st.rerun()
        try:
            booked = [t for t in get_topics() if t.get("is_booked") == 1]
        except Exception as e:
            st.warning(f"Не удалось загрузить темы: {str(e)[:180]}")
            booked = []
        if not booked:
            st.info("Нет занятых тем.")
        else:
            booked_by_subject = {}
            for topic in booked:
                subject_name = str(topic.get("subject") or "Без предмета").strip()
                booked_by_subject.setdefault(subject_name, []).append(topic)
            for subject_name in sorted(booked_by_subject, key=str.casefold):
                subject_topics = sorted(
                    booked_by_subject[subject_name],
                    key=lambda topic: str(topic.get("title") or "").casefold(),
                )
                with st.expander(f"📌 {subject_name} ({len(subject_topics)})", expanded=True):
                    for t in subject_topics:
                        c1, c2 = st.columns([5, 1])
                        with c1:
                            st.markdown(f"🔴 **{t.get('booked_by') or '—'}** · {t.get('title') or 'Без названия'}")
                        with c2:
                            if st.button("Снять", key=f"ub_{t.get('sheet_row', t['id'])}", type="primary"):
                                ok, msg = _unbook(t)
                                st.success(msg) if ok else st.error(msg)
                                st.rerun()
        st.divider()
        st.subheader("Забронировать за ученика")
        try:
            free_topics = get_topics(only_free=True)
        except Exception:
            free_topics = []
        if free_topics:
            with st.form("teacher_book_form"):
                tb_name = st.text_input("ФИО")
                tb_class = st.selectbox("Класс", CLASSES, key="tb_class")
                options = {f"{t['subject']} — {t['title']}": t for t in free_topics}
                tb_label = st.selectbox("Тема", list(options.keys()))
                if st.form_submit_button("Забронировать", type="primary"):
                    if tb_name.strip():
                        ok, msg = _book(options[tb_label], tb_name.strip(), tb_class)
                        st.success(msg) if ok else st.error(msg)
                        if ok: st.rerun()
        st.divider()
        st.subheader("Управление темами")
        if st.button("🔄 Обновить список", key="refresh_all_topics"):
            get_topics_cached.clear(); st.rerun()
        try:
            topics = get_topics()
        except Exception as e:
            st.warning(f"Не удалось загрузить темы: {str(e)[:180]}")
            topics = []
        if topics:
            topics_by_subject = {}
            for topic in topics:
                subject_name = str(topic.get("subject") or "Без предмета").strip()
                topics_by_subject.setdefault(subject_name, []).append(topic)

            st.caption("Темы сгруппированы по предметам; внутри каждого предмета — по алфавиту.")
            for subject_name in sorted(topics_by_subject, key=str.casefold):
                subject_topics = sorted(
                    topics_by_subject[subject_name],
                    key=lambda topic: str(topic.get("title") or "").casefold(),
                )
                with st.expander(f"📚 {subject_name} ({len(subject_topics)})", expanded=True):
                    for t in subject_topics:
                        status = "🔴" if t["is_booked"] else "🟢"
                        with st.expander(f"{status} {t.get('title') or 'Без названия'}"):
                            if t["is_booked"] and st.button("🔓 Снять бронь", key=f"unbook_r{t.get('sheet_row', t['id'])}"):
                                _unbook(t); st.rerun()
                            with st.form(key=f"edit_{t['id']}"):
                                topic_grade_options = ["8", "Для всех классов"]
                                current_grade = str(t.get("grade") or "").strip()
                                if current_grade and current_grade not in topic_grade_options:
                                    topic_grade_options.append(current_grade)  # preserve older topic values
                                eg = st.selectbox(
                                    "Класс",
                                    topic_grade_options,
                                    index=topic_grade_options.index(current_grade) if current_grade in topic_grade_options else 0,
                                    key=f"eg_{t['id']}",
                                )
                                es = st.text_input("Предмет", value=t["subject"], key=f"es_{t['id']}")
                                et = st.text_input("Тема", value=t["title"], key=f"et_{t['id']}")
                                ep = st.text_input("Продукт", value=t["product"] or "", key=f"ep_{t['id']}")
                                ed = st.text_input("Дедлайн", value=t["deadline"] or "", key=f"ed_{t['id']}")
                                e_desc = st.text_area("Описание", value=t.get("description", ""), key=f"desc_{t['id']}")
                                e_goal = st.text_area("Цель проекта", value=t.get("goal", ""), key=f"goal_{t['id']}")
                                e_result = st.text_area("Ожидаемый результат", value=t.get("expected_result", ""), key=f"result_{t['id']}")
                                e_recommend = st.text_area("Рекомендации", value=t.get("recommendations", ""), key=f"recommend_{t['id']}")
                                e_criteria = st.text_area("Критерии оценки", value=t.get("criteria", ""), key=f"criteria_{t['id']}")
                                if st.form_submit_button("💾 Сохранить"):
                                    update_topic(t["id"], eg, es, et, ep, ed, e_desc, e_goal, e_result, e_recommend, e_criteria); st.rerun()
                            if t.get("is_booked"):
                                st.caption("Чтобы удалить эту тему, сначала снимите бронь.")
                            else:
                                confirm_delete = st.checkbox(
                                    "Подтверждаю удаление этой темы",
                                    key=f"confirm_delete_topic_{t['id']}",
                                )
                                if st.button(
                                    "🗑 Удалить тему",
                                    key=f"delete_topic_{t['id']}",
                                    disabled=not confirm_delete,
                                ):
                                    ok, message = delete_topic(t["id"])
                                    if ok:
                                        st.success(message)
                                        st.rerun()
                                    else:
                                        st.error(message)
        else:
            st.info("Тем пока нет.")

        st.divider()
        st.subheader("📑 Шаблоны оглавлений для всех тем")
        st.caption("Таблица автоматически сопоставляет каждой теме один из восьми шаблонов. Если автоматический выбор не подходит, выберите тему ниже и задайте другой шаблон вручную. Ручной выбор сохраняется отдельно и не меняет название темы, бронь или данные ученика.")
        try:
            all_outline_topics = get_topics()
            outline_overrides = get_topic_template_overrides()
            import pandas as pd
            outline_rows = []
            for item in all_outline_topics:
                tid = str(item.get("id", ""))
                auto_id = classify_topic(item)
                final_id = outline_overrides.get(tid, auto_id)
                outline_rows.append({
                    "ID": tid,
                    "Предмет": item.get("subject", ""),
                    "Тема": item.get("title", ""),
                    "Продукт": item.get("product", ""),
                    "Шаблон": f"{final_id}. {TEMPLATE_NAMES[final_id]}",
                    "Назначение": "Изменён учителем" if tid in outline_overrides else "Автоматически",
                })
            outline_df = pd.DataFrame(outline_rows)
            st.caption(f"Всего тем в таблице: {len(outline_df)} · вручную изменено: {len(outline_overrides)}")
            st.dataframe(outline_df, use_container_width=True, hide_index=True)
            st.download_button("⬇️ Скачать таблицу соответствия (CSV)", data=outline_df.to_csv(index=False).encode("utf-8-sig"), file_name="соответствие_тем_шаблонам.csv", mime="text/csv", key="download_outline_mapping")
            topic_choices = {
                f"ID {row['ID']} · {row['Тема']}": row
                for row in outline_rows
            }
            if topic_choices:
                chosen_label = st.selectbox("Тема для ручной настройки шаблона", list(topic_choices.keys()), key="outline_topic_choice")
                chosen = topic_choices[chosen_label]
                current_id = str(chosen["Шаблон"]).split(".", 1)[0]
                template_options = list(TEMPLATE_NAMES.keys())
                new_template_id = st.selectbox(
                    "Тип шаблона",
                    template_options,
                    index=template_options.index(current_id),
                    format_func=lambda value: f"{value}. {TEMPLATE_NAMES[value]}",
                    key=f"outline_template_select_{chosen['ID']}",
                )
                if st.button("💾 Сохранить тип шаблона", key=f"save_outline_template_{chosen['ID']}", type="primary"):
                    ok, msg = set_topic_template_override(chosen["ID"], new_template_id)
                    st.success(msg) if ok else st.error(msg)
                    if ok:
                        st.rerun()
                with st.expander("Предварительный просмотр оглавления"):
                    preview_topic = next((x for x in all_outline_topics if str(x.get("id")) == str(chosen["ID"])), {})
                    for outline_line in get_outline(preview_topic, new_template_id):
                        st.write(outline_line)
        except Exception as e:
            st.warning(f"Не удалось загрузить таблицу шаблонов: {str(e)[:180]}")

    with tab_t3:
        st.subheader("Добавить тему")
        with st.form("add_one", clear_on_submit=True):
            ng = st.selectbox("Класс", ["8", "Для всех классов"], help="Тему с вариантом «Для всех классов» смогут выбрать ученики любого класса.")
            ns = st.text_input("Предмет")
            nt = st.text_input("Тема")
            np_ = st.text_input("Продукт")
            nd = st.text_input("Дедлайн")
            n_desc = st.text_area("Описание темы")
            n_goal = st.text_area("Цель проекта")
            n_result = st.text_area("Ожидаемый результат")
            n_recommend = st.text_area("Рекомендации")
            n_criteria = st.text_area("Критерии оценки")
            if st.form_submit_button("Добавить", type="primary"):
                if not ns.strip() or not nt.strip():
                    st.error("Заполните обязательные поля: «Предмет» и «Тема».")
                else:
                    try:
                        new_topic_id = add_topic(
                            ng, ns.strip(), nt.strip(), np_.strip(), nd.strip(),
                            n_desc, n_goal, n_result, n_recommend, n_criteria,
                        )
                        st.success(f"Тема сохранена в Google Таблицы (ID {new_topic_id}). Обновляю список…")
                        st.rerun()
                    except Exception as e:
                        st.error(f"Не удалось сохранить тему в Google Таблицы: {str(e)[:400]}")
                        st.info("Тема не считается добавленной, пока приложение не подтвердит её сохранение. Проверьте лист topics и попробуйте ещё раз.")
        bulk_text = st.text_area("Массово (класс;предмет;тема;продукт;дедлайн)", height=120)
        if st.button("Загрузить пакет"):
            rows = []
            for line in bulk_text.strip().splitlines():
                parts = [p.strip() for p in line.split(";")]
                if len(parts) >= 3:
                    rows.append({"grade": parts[0], "subject": parts[1], "title": parts[2],
                                 "product": parts[3] if len(parts) > 3 else "",
                                 "deadline": parts[4] if len(parts) > 4 else ""})
            if rows:
                st.success(f"Добавлено: {add_topics_bulk(rows)}"); st.rerun()

    with tab_t4:
        st.subheader("Материалы")
        with st.form("add_mat_link", clear_on_submit=True):
            mt = st.text_input("Название")
            md = st.text_area("Описание", height=60)
            ml = st.text_input("Ссылка на файл")
            if st.form_submit_button("Опубликовать по ссылке", type="primary"):
                try:
                    add_material_by_link(mt, md, ml); st.success("Ок"); st.rerun()
                except Exception as e:
                    st.error(str(e))
        for m in get_materials():
            with st.expander(m["title"]):
                if m.get("drive_link"):
                    st.markdown(f"[Открыть]({m['drive_link']})")
                if st.button("Удалить", key=f"delmat_{m['id']}"):
                    delete_material(m["id"]); st.rerun()

    with tab_t5:
        st.subheader("📢 Объявления")
        with st.form("add_ann", clear_on_submit=True):
            at = st.text_input("Заголовок")
            ax = st.text_area("Текст", height=120)
            if st.form_submit_button("Опубликовать", type="primary"):
                ok, msg = add_announcement(at, ax)
                if ok: st.success(msg); st.rerun()
                else: st.error(msg)
        for a in get_announcements(only_active=False):
            status = "🟢 активно" if a["is_active"] else "⚪ скрыто"
            with st.expander(f"{status} · {a['title']}"):
                with st.form(key=f"edit_ann_{a['id']}"):
                    et = st.text_input("Заголовок", value=a["title"], key=f"at_{a['id']}")
                    ex = st.text_area("Текст", value=a["text"], height=80, key=f"ax_{a['id']}")
                    b1, b2, b3 = st.columns(3)
                    with b1:
                        if st.form_submit_button("💾 Сохранить"):
                            update_announcement(a["id"], et, ex, is_active=bool(a["is_active"])); st.rerun()
                    with b2:
                        if st.form_submit_button("Скрыть" if a["is_active"] else "Показать"):
                            set_announcement_active(a["id"], not a["is_active"]); st.rerun()
                    with b3:
                        if st.form_submit_button("🗑 Удалить"):
                            delete_announcement(a["id"]); st.rerun()

    with tab_t6:
        st.subheader("Вопросы учеников")
        q_filter = st.selectbox("Статус", ["Все", "новый", "в работе", "отвечен", "закрыт"], key="q_filter")
        q_search = st.text_input("Поиск", key="q_search")
        qs = get_questions(status=None if q_filter == "Все" else q_filter, search=q_search or None)
        for q in qs:
            mark = {"новый": "🔵", "в работе": "🟡", "отвечен": "🟢", "закрыт": "⚪"}.get(q["status"], "⚪")
            with st.expander(f"{mark} {q['student_name']} ({q['student_class']}) — {q['created_at']}", expanded=(q["status"] == "новый")):
                st.write(f"**Вопрос:** {q['question']}")
                if q.get("answer"):
                    st.success(f"**Ответ:** {q['answer']}")
                ans = st.text_area("Ответ", value=q.get("answer") or "", key=f"ans_{q['id']}", height=80)
                b1, b2, b3 = st.columns(3)
                with b1:
                    if st.button("💾 Ответить", key=f"aq_{q['id']}", type="primary"):
                        ok, msg = answer_question(q["id"], ans)
                        st.success(msg) if ok else st.error(msg)
                        if ok: st.rerun()
                with b2:
                    if st.button("🟡 В работе", key=f"qw_{q['id']}"):
                        mark_question_status(q["id"], "в работе"); st.rerun()
                with b3:
                    if st.button("Закрыть", key=f"qc_{q['id']}"):
                        mark_question_status(q["id"], "закрыт"); st.rerun()

    with tab_t7:
        st.subheader("🏅 Выдача значков")
        st.caption("Автоматически: тема, сдача, доработка, принято, вопрос. Вручную: помощник, защита и любые ещё не выданные.")
        with st.form("teacher_award", clear_on_submit=True):
            aw_name = st.text_input("ФИО ученика")
            aw_class = st.selectbox("Класс", CLASSES, key="aw_class")
            badge_labels = {f"{m['icon']} {m['title']} (+{m['points']})": code for code, m in BADGES.items()}
            aw_badge_label = st.selectbox("Значок", list(badge_labels.keys()))
            aw_details = st.text_input("Комментарий", placeholder="за устную защиту / помощь в классе")
            if st.form_submit_button("Выдать значок", type="primary"):
                ok, msg = teacher_award_badge(aw_name.strip(), badge_labels[aw_badge_label], aw_class, aw_details.strip())
                if ok: st.success(msg); st.rerun()
                else: st.error(msg)
        st.markdown("#### Численность класса (для командного бонуса 80%)")
        with st.form("class_size_form"):
            cs_class = st.selectbox("Класс", CLASSES, key="cs_class")
            cs_count = st.number_input("Сколько учеников в классе", min_value=1, max_value=40, value=25)
            if st.form_submit_button("Сохранить численность"):
                ok, msg = game.set_class_size(cs_class, cs_count)
                st.success(msg) if ok else st.error(msg)
                if ok: st.rerun()
        st.markdown("#### Командная цель класса")
        for cls in CLASSES:
            prog = game.get_class_progress(cls)
            if prog["configured"]:
                st.caption(f"{cls}: {prog['selected_count']}/{prog['student_count']} ({prog['percent']}%)" + (" · 🏆 бонус получен" if prog["awarded"] else ""))
        st.markdown("#### Справка по значкам")
        for code, m in BADGES.items():
            st.caption(f"{m['icon']} **{m['title']}** — {m['description']} _(+{m['points']})_")
        st.markdown("#### Уровни")
        for lv in LEVELS:
            st.caption(f"{lv['icon']} Уровень {lv['level']}: **{lv['title']}** — от {lv['min_points']} баллов")

    with tab_t8:
        try:
            all_topics = get_topics(); all_subs = get_submissions()
        except Exception as e:
            st.warning(str(e)[:200]); all_topics, all_subs = [], []
        booked_for_doc = [
            t for t in all_topics
            if t.get("is_booked") == 1 and str(t.get("title") or "").strip()
        ]

        # Класс ученика сохраняется в достижении «Тема выбрана».
        # Для старых записей дополнительно проверяем класс в отправленных работах.
        student_classes = {}
        try:
            for submission in get_submissions():
                student = str(submission.get("student_name") or "").strip()
                cls = str(submission.get("student_class") or "").strip()
                if student and cls:
                    student_classes.setdefault(student, cls)
        except Exception:
            pass

        for topic in booked_for_doc:
            student = str(topic.get("booked_by") or "").strip()
            cls = student_classes.get(student, "")
            if student:
                try:
                    achievements = get_student_achievements(student)
                    topic_badges = [
                        a for a in achievements
                        if a.get("badge_code") == "topic"
                        and str(a.get("details") or "").strip() == str(topic.get("title") or "").strip()
                        and str(a.get("student_class") or "").strip()
                    ]
                    if topic_badges:
                        cls = topic_badges[-1].get("student_class") or cls
                except Exception:
                    pass
            topic["_export_class"] = cls or "Класс не указан"

        class_order = {name: index for index, name in enumerate(CLASSES)}
        # Сначала группируем по классу, затем сортируем учеников по ФИО.
        # Если у одного ученика несколько тем, они окажутся рядом.
        booked_for_doc.sort(key=lambda t: (
            class_order.get(t.get("_export_class"), len(class_order)),
            str(t.get("_export_class") or "").casefold(),
            str(t.get("booked_by") or "").strip().casefold(),
            str(t.get("title") or "").strip().casefold(),
        ))

        doc = Document()
        section = doc.sections[0]
        section.top_margin = Cm(1.5)
        section.bottom_margin = Cm(1.5)
        section.left_margin = Cm(1.5)
        section.right_margin = Cm(1.5)

        heading = doc.add_heading("Забронированные темы проектов", level=1)
        heading.alignment = WD_ALIGN_PARAGRAPH.CENTER
        table = doc.add_table(rows=1, cols=4)
        table.style = "Table Grid"
        table.alignment = WD_TABLE_ALIGNMENT.CENTER
        table.autofit = False
        widths = [Cm(1), Cm(10), Cm(6), Cm(4)]
        headers = ["№", "Тема", "ФИО", "Роспись"]
        for cell, label, width in zip(table.rows[0].cells, headers, widths):
            cell.text = label
            cell.width = width
            cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
            for paragraph in cell.paragraphs:
                for run in paragraph.runs:
                    run.bold = True
                    run.font.name = "Times New Roman"
                    run.font.size = Pt(12)

        current_class = None
        topic_number = 0
        for topic in booked_for_doc:
            cls = topic.get("_export_class", "Класс не указан")
            if cls != current_class:
                class_cells = table.add_row().cells
                class_cells[0].merge(class_cells[1]).merge(class_cells[2]).merge(class_cells[3])
                class_cells[0].text = cls
                for paragraph in class_cells[0].paragraphs:
                    for run in paragraph.runs:
                        run.bold = True
                        run.font.name = "Times New Roman"
                        run.font.size = Pt(11)
                current_class = cls

            topic_number += 1
            cells = table.add_row().cells
            values = [str(topic_number),
                      str(topic.get("title") or "").strip(),
                      str(topic.get("booked_by") or "").strip(), ""]
            for cell, value, width in zip(cells, values, widths):
                cell.text = value
                cell.width = width
                cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
                for paragraph in cell.paragraphs:
                    for run in paragraph.runs:
                        run.font.name = "Times New Roman"
                        run.font.size = Pt(11)

        doc_buffer = io.BytesIO()
        doc.save(doc_buffer)
        doc_buffer.seek(0)
        st.download_button(
            "📄 Скачать забронированные темы (Word)",
            data=doc_buffer.getvalue(),
            file_name="zabronirovannye_temy.docx",
            mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            disabled=not booked_for_doc,
            help="В документ попадут только забронированные темы. Колонка «Роспись» останется пустой для подписи от руки.",
        )
        st.caption(f"В документе будет строк: {len(booked_for_doc)}")
        st.download_button("Темы CSV", data=topics_to_csv(all_topics), file_name="topics.csv", mime="text/csv")
        st.download_button("Работы CSV", data=submissions_to_csv(all_subs), file_name="subs.csv", mime="text/csv")
        st.metric("Тем", len(all_topics)); st.metric("Работ", len(all_subs)); st.metric("Вопросов", len(get_questions()))

    with tab_t9:
        for L in get_action_log(150):
            st.text(f"{L['timestamp']} | {L['actor']} | {L['action']} | {L['details']}")

    with tab_t10:
        st.subheader("🔎 Поиск по темам и ученикам")
        st.caption("Ищите по названию темы, предмету или продукту. Для поиска ученика достаточно ввести часть фамилии.")
        search_col1, search_col2 = st.columns(2)
        with search_col1:
            topic_query = st.text_input("Поиск по темам", placeholder="Например: биология, экология, проект")
        with search_col2:
            student_query = st.text_input("Поиск по фамилии ученика", placeholder="Введите фамилию или её часть")

        if topic_query.strip():
            st.markdown("#### Найденные темы")
            try:
                found_topics = get_topics(search=topic_query.strip())
            except Exception as e:
                st.warning(f"Не удалось выполнить поиск по темам: {str(e)[:160]}")
                found_topics = []
            if found_topics:
                for t in found_topics:
                    status = "🔴 занята" if t.get("is_booked") else "🟢 свободна"
                    student_info = f" · Ученик: {t.get('booked_by')}" if t.get("booked_by") else ""
                    st.write(f"**{t.get('subject', '—')} — {t.get('title', '—')}** · {status}{student_info}")
                    if t.get("product"):
                        st.caption(f"Продукт: {t['product']}")
            else:
                st.info("По этому запросу темы не найдены.")

        if student_query.strip():
            query = student_query.strip().casefold()
            st.markdown("#### Найденные ученики")
            try:
                all_topics_for_search = get_topics()
                all_submissions_for_search = get_submissions()
                all_questions_for_search = get_questions()
                matched_bookings = [t for t in all_topics_for_search
                                    if t.get("is_booked") == 1 and query in str(t.get("booked_by", "")).casefold()]
                matched_submissions = [s for s in all_submissions_for_search
                                       if query in str(s.get("student_name", "")).casefold()]
                matched_questions = [q for q in all_questions_for_search
                                     if query in str(q.get("student_name", "")).casefold()]
                matched_names = sorted({
                    str(t.get("booked_by", "")).strip() for t in matched_bookings if t.get("booked_by")
                } | {
                    str(s.get("student_name", "")).strip() for s in matched_submissions if s.get("student_name")
                } | {
                    str(q.get("student_name", "")).strip() for q in matched_questions if q.get("student_name")
                }, key=str.casefold)
            except Exception as e:
                st.warning(f"Не удалось выполнить поиск по ученикам: {str(e)[:160]}")
                matched_bookings, matched_submissions, matched_questions, matched_names = [], [], [], []

            if not matched_names:
                st.info("Ученики с такой фамилией не найдены.")
            else:
                for student_name in matched_names:
                    st.markdown(f"**👤 {student_name}**")
                    student_bookings = [t for t in matched_bookings if t.get("booked_by", "").strip() == student_name]
                    student_submissions = [s for s in matched_submissions if s.get("student_name", "").strip() == student_name]
                    student_questions = [q for q in matched_questions if q.get("student_name", "").strip() == student_name]
                    if student_bookings:
                        for t in student_bookings:
                            st.write(f"🔴 Забронирована тема: {t.get('subject', '—')} — {t.get('title', '—')} ({t.get('grade', 'класс не указан')})")
                    if student_submissions:
                        for s in student_submissions:
                            st.write(f"📄 Работа: {s.get('title', '—')} · {s.get('subject', '—')} · статус: {s.get('status', '—')}")
                    if student_questions:
                        st.write(f"💬 Вопросов учителю: {len(student_questions)}")
                    st.divider()

st.sidebar.markdown("---")
try:
    _anns = get_announcements(only_active=True)
except Exception:
    _anns = []
if _anns:
    st.sidebar.markdown("### 📢 Объявления")
    for a in _anns:
        st.sidebar.info(f"**{a['title']}**\n\n{a['text']}")
        if a.get("updated_at") or a.get("created_at"):
            st.sidebar.caption(a.get("updated_at") or a.get("created_at"))
else:
    st.sidebar.caption("Объявлений пока нет")
st.sidebar.caption("Данные: Google Таблицы и Диск")
