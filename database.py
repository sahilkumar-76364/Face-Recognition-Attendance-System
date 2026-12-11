import sqlite3
from datetime import datetime

BASE_DIR = __import__('os').path.dirname(__file__)
DB_PATH = __import__('os').path.join(BASE_DIR, 'attendance.db')


def connect():
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    return con


def init_db():
    con = connect()
    con.execute("CREATE TABLE IF NOT EXISTS students (id INTEGER PRIMARY KEY AUTOINCREMENT, student_code TEXT UNIQUE, name TEXT NOT NULL, class_name TEXT DEFAULT '', created_at TEXT NOT NULL)")
    con.execute("CREATE TABLE IF NOT EXISTS attendance (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, timestamp TEXT NOT NULL)")
    cols={r[1] for r in con.execute("PRAGMA table_info(attendance)").fetchall()}
    if 'student_id' not in cols: con.execute("ALTER TABLE attendance ADD COLUMN student_id INTEGER")
    if 'status' not in cols: con.execute("ALTER TABLE attendance ADD COLUMN status TEXT NOT NULL DEFAULT 'Present'")
    if 'confidence' not in cols: con.execute("ALTER TABLE attendance ADD COLUMN confidence REAL")
    con.execute("CREATE INDEX IF NOT EXISTS ix_attendance_date ON attendance(substr(timestamp,1,10))")
    con.commit(); con.close()


def migrate_legacy():
    """Import existing attendance.csv and data folders without destroying old files."""
    init_db()
    import os, csv, re
    con = connect()
    now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    data_dir = os.path.join(BASE_DIR, 'data')
    if os.path.isdir(data_dir):
        for name in sorted(os.listdir(data_dir)):
            path = os.path.join(data_dir, name)
            if not os.path.isdir(path):
                continue
            exists = con.execute('SELECT id FROM students WHERE name=? OR student_code=?', (name, name)).fetchone()
            if not exists:
                code = 'STU-' + re.sub(r'[^A-Za-z0-9]+', '', name).upper()[:12]
                if not code or con.execute('SELECT 1 FROM students WHERE student_code=?', (code,)).fetchone():
                    code = None
                con.execute('INSERT INTO students(student_code,name,class_name,created_at) VALUES(?,?,?,?)', (code,name,'',now))

    csv_path = os.path.join(BASE_DIR, 'attendance.csv')
    if os.path.exists(csv_path):
        with open(csv_path, newline='', encoding='utf-8-sig') as f:
            for row in csv.DictReader(f):
                name = (row.get('name') or '').strip()
                ts = (row.get('timestamp') or '').strip()
                if not name or not ts:
                    continue
                st = con.execute('SELECT id FROM students WHERE name=?', (name,)).fetchone()
                if not st:
                    code = 'STU-' + re.sub(r'[^A-Za-z0-9]+', '', name).upper()[:12]
                    if con.execute('SELECT 1 FROM students WHERE student_code=?', (code,)).fetchone(): code = None
                    con.execute('INSERT INTO students(student_code,name,class_name,created_at) VALUES(?,?,?,?)',(code,name,'',now))
                    st = con.execute('SELECT id FROM students WHERE name=?', (name,)).fetchone()
                sid = st['id']
                exists = con.execute('SELECT id FROM attendance WHERE student_id=? AND timestamp=?',(sid,ts)).fetchone()
                if not exists:
                    con.execute('INSERT INTO attendance(student_id,name,timestamp,status) VALUES(?,?,?,?)', (sid,name,ts,'Present'))
    con.commit()
    con.close()


def get_student(student_id):
    con = connect(); row = con.execute('SELECT * FROM students WHERE id=?',(student_id,)).fetchone(); con.close(); return row


def get_student_by_key(key):
    con=connect(); row=con.execute('SELECT * FROM students WHERE student_code=? OR name=?',(key,key)).fetchone(); con.close(); return row


def mark_attendance(name_or_key, confidence=None):
    con = connect()
    row = con.execute('SELECT * FROM students WHERE student_code=? OR name=?',(name_or_key,name_or_key)).fetchone()
    sid = row['id'] if row else None
    display_name = row['name'] if row else name_or_key
    now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    today = now[:10]
    if sid:
        existing = con.execute('SELECT id FROM attendance WHERE student_id=? AND substr(timestamp,1,10)=?',(sid,today)).fetchone()
        if existing:
            con.close(); return False, display_name
    else:
        existing = con.execute('SELECT id FROM attendance WHERE name=? AND substr(timestamp,1,10)=?',(display_name,today)).fetchone()
        if existing:
            con.close(); return False, display_name
    con.execute('INSERT INTO attendance(student_id,name,timestamp,status,confidence) VALUES(?,?,?,?,?)',(sid,display_name,now,'Present',confidence))
    con.commit(); con.close(); return True, display_name
