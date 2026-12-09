import sqlite3
from pathlib import Path
from datetime import date
import pandas as pd
import streamlit as st

DB_PATH = Path(__file__).with_name("workload.db")

st.set_page_config(page_title="АРМ учебной нагрузки", page_icon="📚", layout="wide")

def connect():
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.execute("PRAGMA foreign_keys = ON")
    return conn

def init_db():
    with connect() as con:
        con.executescript("""
        CREATE TABLE IF NOT EXISTS teachers(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            full_name TEXT NOT NULL,
            position TEXT NOT NULL DEFAULT 'Преподаватель',
            department TEXT NOT NULL DEFAULT 'Кафедра',
            rate REAL NOT NULL DEFAULT 1.0
        );
        CREATE TABLE IF NOT EXISTS groups_list(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL UNIQUE,
            course INTEGER NOT NULL DEFAULT 1,
            students_count INTEGER NOT NULL DEFAULT 0
        );
        CREATE TABLE IF NOT EXISTS disciplines(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL UNIQUE,
            code TEXT DEFAULT ''
        );
        CREATE TABLE IF NOT EXISTS loads(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            teacher_id INTEGER NOT NULL,
            discipline_id INTEGER NOT NULL,
            group_id INTEGER NOT NULL,
            semester TEXT NOT NULL,
            academic_year TEXT NOT NULL,
            lecture_hours INTEGER NOT NULL DEFAULT 0,
            practice_hours INTEGER NOT NULL DEFAULT 0,
            lab_hours INTEGER NOT NULL DEFAULT 0,
            consultation_hours INTEGER NOT NULL DEFAULT 0,
            exam_hours INTEGER NOT NULL DEFAULT 0,
            completed_hours INTEGER NOT NULL DEFAULT 0,
            notes TEXT DEFAULT '',
            FOREIGN KEY(teacher_id) REFERENCES teachers(id) ON DELETE CASCADE,
            FOREIGN KEY(discipline_id) REFERENCES disciplines(id) ON DELETE CASCADE,
            FOREIGN KEY(group_id) REFERENCES groups_list(id) ON DELETE CASCADE
        );
        """)
        count = con.execute("SELECT COUNT(*) FROM teachers").fetchone()[0]
        if count == 0:
            con.executemany("INSERT INTO teachers(full_name,position,department,rate) VALUES(?,?,?,?)", [
                ("Иванов И.И.", "Старший преподаватель", "Информационные системы", 1.0),
                ("Петрова А.А.", "Доцент", "Информационные системы", 1.0),
                ("Садыков Н.Н.", "Преподаватель", "Информационные системы", 0.75),
            ])
            con.executemany("INSERT INTO groups_list(name,course,students_count) VALUES(?,?,?)", [
                ("ИС-24А-1", 3, 24), ("ИС-24Б-1", 3, 22), ("ИС-25А-1", 2, 26)
            ])
            con.executemany("INSERT INTO disciplines(name,code) VALUES(?,?)", [
                ("Базы данных", "IS301"), ("Программирование", "IS205"), ("Системный анализ", "IS310")
            ])
            con.executemany("""INSERT INTO loads(
                teacher_id,discipline_id,group_id,semester,academic_year,
                lecture_hours,practice_hours,lab_hours,consultation_hours,exam_hours,completed_hours,notes
            ) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)""", [
                (1,1,1,"Осенний","2026–2027",18,18,0,2,2,20,"Пример учебной нагрузки"),
                (2,2,2,"Осенний","2026–2027",16,16,24,2,2,30,"Лабораторные занятия"),
                (3,3,3,"Осенний","2026–2027",12,18,0,2,2,10,""),
            ])

def read_df(query, params=()):
    with connect() as con:
        return pd.read_sql_query(query, con, params=params)

def options(table, label_col="name"):
    return read_df(f"SELECT id, {label_col} AS label FROM {table} ORDER BY label")

init_db()

st.title("📚 АРМ ответственного за учебную нагрузку преподавателей")
st.caption("Автоматизация распределения, учёта и контроля учебной нагрузки кафедры")

with st.sidebar:
    st.header("Навигация")
    page = st.radio("Раздел", [
        "Главная панель", "Преподаватели", "Группы", "Дисциплины",
        "Распределение нагрузки", "Выполнение нагрузки", "Отчёты"
    ])
    st.divider()
    st.caption("Вариант 7 · Streamlit + SQLite")

if page == "Главная панель":
    loads = read_df("""
        SELECT l.*, t.full_name teacher, d.name discipline, g.name group_name
        FROM loads l JOIN teachers t ON t.id=l.teacher_id
        JOIN disciplines d ON d.id=l.discipline_id
        JOIN groups_list g ON g.id=l.group_id
    """)
    teachers = read_df("SELECT * FROM teachers")
    groups = read_df("SELECT * FROM groups_list")
    if not loads.empty:
        cols = ["lecture_hours","practice_hours","lab_hours","consultation_hours","exam_hours"]
        loads["planned_hours"] = loads[cols].sum(axis=1)
        planned = int(loads.planned_hours.sum())
        done = int(loads.completed_hours.sum())
        completion = round(done / planned * 100, 1) if planned else 0
    else:
        planned = done = completion = 0
    c1,c2,c3,c4 = st.columns(4)
    c1.metric("Преподаватели", len(teachers))
    c2.metric("Академические группы", len(groups))
    c3.metric("Запланировано часов", planned)
    c4.metric("Выполнено часов", f"{done} ({completion}%)")
    st.subheader("Сводная нагрузка преподавателей")
    if not loads.empty:
        loads["План, ч"] = loads[["lecture_hours","practice_hours","lab_hours","consultation_hours","exam_hours"]].sum(axis=1)
        summary = loads.groupby("teacher", as_index=False)[["План, ч","completed_hours"]].sum()
        summary = summary.rename(columns={"teacher":"Преподаватель","completed_hours":"Выполнено, ч"})
        summary["Осталось, ч"] = summary["План, ч"] - summary["Выполнено, ч"]
        st.dataframe(summary, use_container_width=True, hide_index=True)
        st.subheader("План и выполнение")
        chart = summary.set_index("Преподаватель")[["План, ч","Выполнено, ч"]]
        st.bar_chart(chart)
    else:
        st.info("Пока нет записей о нагрузке. Добавьте данные в соответствующих разделах.")

elif page == "Преподаватели":
    st.subheader("Справочник преподавателей")
    with st.form("teacher_form", clear_on_submit=True):
        name = st.text_input("ФИО преподавателя")
        position = st.selectbox("Должность", ["Преподаватель","Старший преподаватель","Доцент","Профессор","Ассистент"])
        department = st.text_input("Кафедра", "Информационные системы")
        rate = st.number_input("Ставка", 0.1, 2.0, 1.0, 0.1)
        submitted = st.form_submit_button("Добавить преподавателя")
        if submitted:
            if not name.strip():
                st.error("Введите ФИО.")
            else:
                with connect() as con:
                    con.execute("INSERT INTO teachers(full_name,position,department,rate) VALUES(?,?,?,?)",
                                (name.strip(),position,department.strip(),rate))
                st.success("Преподаватель добавлен.")
                st.rerun()
    df = read_df("SELECT id AS ID, full_name AS 'ФИО', position AS 'Должность', department AS 'Кафедра', rate AS 'Ставка' FROM teachers")
    st.dataframe(df, use_container_width=True, hide_index=True)
    if not df.empty:
        selected = st.selectbox("Удалить преподавателя (вместе с его назначенной нагрузкой)", df["ID"].tolist())
        if st.button("Удалить выбранного преподавателя"):
            with connect() as con: con.execute("DELETE FROM teachers WHERE id=?", (int(selected),))
            st.rerun()

elif page == "Группы":
    st.subheader("Академические группы")
    with st.form("group_form", clear_on_submit=True):
        name = st.text_input("Название группы")
        course = st.number_input("Курс", 1, 6, 1)
        students = st.number_input("Количество студентов", 0, 100, 0)
        submitted = st.form_submit_button("Добавить группу")
        if submitted:
            try:
                with connect() as con:
                    con.execute("INSERT INTO groups_list(name,course,students_count) VALUES(?,?,?)",
                                (name.strip(),int(course),int(students)))
                st.success("Группа добавлена.")
                st.rerun()
            except sqlite3.IntegrityError:
                st.error("Такая группа уже существует или название пустое.")
    df = read_df("SELECT id AS ID,name AS 'Группа',course AS 'Курс',students_count AS 'Количество студентов' FROM groups_list")
    st.dataframe(df, use_container_width=True, hide_index=True)
    if not df.empty:
        selected = st.selectbox("ID группы для удаления", df["ID"].tolist())
        if st.button("Удалить выбранную группу"):
            with connect() as con: con.execute("DELETE FROM groups_list WHERE id=?", (int(selected),))
            st.rerun()

elif page == "Дисциплины":
    st.subheader("Справочник дисциплин")
    with st.form("discipline_form", clear_on_submit=True):
        name = st.text_input("Название дисциплины")
        code = st.text_input("Код дисциплины")
        submitted = st.form_submit_button("Добавить дисциплину")
        if submitted:
            try:
                with connect() as con:
                    con.execute("INSERT INTO disciplines(name,code) VALUES(?,?)",(name.strip(),code.strip()))
                st.success("Дисциплина добавлена.")
                st.rerun()
            except sqlite3.IntegrityError:
                st.error("Такая дисциплина уже существует или название пустое.")
    df = read_df("SELECT id AS ID,name AS 'Дисциплина',code AS 'Код' FROM disciplines")
    st.dataframe(df, use_container_width=True, hide_index=True)
    if not df.empty:
        selected = st.selectbox("ID дисциплины для удаления", df["ID"].tolist())
        if st.button("Удалить выбранную дисциплину"):
            with connect() as con: con.execute("DELETE FROM disciplines WHERE id=?", (int(selected),))
            st.rerun()

elif page == "Распределение нагрузки":
    st.subheader("Назначение учебной нагрузки")
    teachers = options("teachers","full_name")
    groups = options("groups_list")
    disciplines = options("disciplines")
    if teachers.empty or groups.empty or disciplines.empty:
        st.warning("Сначала добавьте преподавателей, группы и дисциплины.")
    else:
        with st.form("load_form", clear_on_submit=True):
            teacher = st.selectbox("Преподаватель", teachers.label.tolist())
            discipline = st.selectbox("Дисциплина", disciplines.label.tolist())
            group = st.selectbox("Академическая группа", groups.label.tolist())
            a,b = st.columns(2)
            semester = a.selectbox("Семестр", ["Осенний","Весенний","Летний"])
            year = b.text_input("Учебный год", "2026–2027")
            st.markdown("**Часы по видам занятий**")
            x1,x2,x3 = st.columns(3)
            lecture = x1.number_input("Лекции",0,1000,0)
            practice = x2.number_input("Практика",0,1000,0)
            lab = x3.number_input("Лабораторные",0,1000,0)
            x4,x5 = st.columns(2)
            consult = x4.number_input("Консультации",0,1000,0)
            exam = x5.number_input("Экзамены",0,1000,0)
            notes = st.text_input("Примечание")
            submitted = st.form_submit_button("Сохранить нагрузку")
            if submitted:
                ids = {
                    "t": int(teachers.loc[teachers.label==teacher,"id"].iloc[0]),
                    "d": int(disciplines.loc[disciplines.label==discipline,"id"].iloc[0]),
                    "g": int(groups.loc[groups.label==group,"id"].iloc[0])
                }
                if lecture+practice+lab+consult+exam == 0:
                    st.error("Укажите хотя бы один час нагрузки.")
                else:
                    with connect() as con:
                        con.execute("""INSERT INTO loads(teacher_id,discipline_id,group_id,semester,academic_year,
                        lecture_hours,practice_hours,lab_hours,consultation_hours,exam_hours,notes)
                        VALUES(?,?,?,?,?,?,?,?,?,?,?)""",
                        (ids["t"],ids["d"],ids["g"],semester,year.strip(),lecture,practice,lab,consult,exam,notes))
                    st.success("Нагрузка успешно распределена.")
                    st.rerun()
    df = read_df("""SELECT l.id AS ID,t.full_name AS Преподаватель,d.name AS Дисциплина,
        g.name AS Группа,l.semester AS Семестр,l.academic_year AS 'Учебный год',
        l.lecture_hours AS Лекции,l.practice_hours AS Практика,l.lab_hours AS Лабораторные,
        l.consultation_hours AS Консультации,l.exam_hours AS Экзамены,
        (l.lecture_hours+l.practice_hours+l.lab_hours+l.consultation_hours+l.exam_hours) AS 'Всего часов'
        FROM loads l JOIN teachers t ON t.id=l.teacher_id JOIN disciplines d ON d.id=l.discipline_id
        JOIN groups_list g ON g.id=l.group_id ORDER BY t.full_name""")
    st.dataframe(df, use_container_width=True, hide_index=True)
    if not df.empty:
        selected = st.selectbox("Удалить запись нагрузки с ID", df["ID"].tolist())
        if st.button("Удалить выбранную запись"):
            with connect() as con: con.execute("DELETE FROM loads WHERE id=?", (int(selected),))
            st.rerun()

elif page == "Выполнение нагрузки":
    st.subheader("Контроль выполнения учебной нагрузки")
    df = read_df("""SELECT l.id,t.full_name AS Преподаватель,d.name AS Дисциплина,g.name AS Группа,
        l.academic_year AS 'Учебный год',l.semester AS Семестр,
        (l.lecture_hours+l.practice_hours+l.lab_hours+l.consultation_hours+l.exam_hours) AS План,
        l.completed_hours AS Выполнено
        FROM loads l JOIN teachers t ON t.id=l.teacher_id JOIN disciplines d ON d.id=l.discipline_id
        JOIN groups_list g ON g.id=l.group_id ORDER BY t.full_name""")
    if df.empty:
        st.info("Нет назначенной нагрузки.")
    else:
        df["Осталось"] = df["План"] - df["Выполнено"]
        df["Выполнение, %"] = (df["Выполнено"] / df["План"] * 100).round(1)
        st.dataframe(df.drop(columns=["id"]), use_container_width=True, hide_index=True)
        st.markdown("**Обновить выполненные часы**")
        chosen = st.selectbox("Выберите запись", df["id"].tolist(),
                              format_func=lambda x: f"#{x} — {df.loc[df.id==x,'Преподаватель'].iloc[0]} / {df.loc[df.id==x,'Дисциплина'].iloc[0]}")
        row = df.loc[df.id==chosen].iloc[0]
        completed = st.number_input("Фактически проведено часов",0,int(max(row["План"],10000)),int(row["Выполнено"]))
        if st.button("Сохранить выполнение"):
            if completed > row["План"]:
                st.error("Выполненные часы не могут превышать план.")
            else:
                with connect() as con:
                    con.execute("UPDATE loads SET completed_hours=? WHERE id=?",(int(completed),int(chosen)))
                st.success("Данные обновлены.")
                st.rerun()
        st.subheader("Индикатор выполнения по преподавателям")
        st.bar_chart(df.groupby("Преподаватель")[["План","Выполнено"]].sum())

elif page == "Отчёты":
    st.subheader("Отчётность кафедры")
    df = read_df("""SELECT t.full_name AS Преподаватель,t.position AS Должность,
        d.name AS Дисциплина,g.name AS Группа,l.academic_year AS 'Учебный год',
        l.semester AS Семестр,l.lecture_hours AS Лекции,l.practice_hours AS Практика,
        l.lab_hours AS Лабораторные,l.consultation_hours AS Консультации,l.exam_hours AS Экзамены,
        (l.lecture_hours+l.practice_hours+l.lab_hours+l.consultation_hours+l.exam_hours) AS 'План часов',
        l.completed_hours AS 'Выполнено часов'
        FROM loads l JOIN teachers t ON t.id=l.teacher_id JOIN disciplines d ON d.id=l.discipline_id
        JOIN groups_list g ON g.id=l.group_id ORDER BY t.full_name""")
    if not df.empty:
        teacher_filter = st.selectbox("Фильтр по преподавателю", ["Все"] + sorted(df["Преподаватель"].unique().tolist()))
        if teacher_filter != "Все":
            df = df[df["Преподаватель"] == teacher_filter]
        st.dataframe(df, use_container_width=True, hide_index=True)
        csv = df.to_csv(index=False).encode("utf-8-sig")
        st.download_button("⬇️ Скачать отчёт в CSV", csv, "otchet_uchebnaya_nagruzka.csv", "text/csv")
        st.metric("Итого запланировано часов", int(df["План часов"].sum()))
        st.metric("Итого выполнено часов", int(df["Выполнено часов"].sum()))
    else:
        st.info("Нет данных для формирования отчёта.")

st.divider()
st.caption("АРМ ответственного за учебную нагрузку преподавателей · Учебный проект")
