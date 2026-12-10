import os, sqlite3, uuid
from datetime import datetime
from functools import wraps
from pathlib import Path
from flask import Flask, render_template, request, redirect, url_for, session, flash, abort, send_from_directory
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename

BASE = Path(__file__).resolve().parent
UPLOAD_DIR = BASE / "uploads"
UPLOAD_DIR.mkdir(exist_ok=True)
DB_PATH = BASE / "rovexa.db"
ALLOWED = {"png", "jpg", "jpeg", "webp"}
app = Flask(__name__)
app.config.update(
    SECRET_KEY=os.getenv("ROVEXA_SECRET_KEY", "change-this-development-secret"),
    MAX_CONTENT_LENGTH=5 * 1024 * 1024,
    UPLOAD_FOLDER=str(UPLOAD_DIR),
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax"
)

def db():
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys=ON")
    return con

def init_db():
    with db() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS users(
          id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, email TEXT UNIQUE NOT NULL,
          password TEXT NOT NULL, role TEXT NOT NULL DEFAULT 'citizen', phone TEXT DEFAULT '',
          created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS complaints(
          id INTEGER PRIMARY KEY AUTOINCREMENT, code TEXT UNIQUE NOT NULL, user_id INTEGER NOT NULL,
          title TEXT NOT NULL, category TEXT NOT NULL, description TEXT NOT NULL,
          severity TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'Submitted',
          location TEXT NOT NULL, latitude REAL, longitude REAL, photo TEXT,
          repair_photo TEXT, assigned_to TEXT DEFAULT '', created_at TEXT NOT NULL,
          updated_at TEXT NOT NULL, FOREIGN KEY(user_id) REFERENCES users(id)
        );
        CREATE TABLE IF NOT EXISTS supports(
          id INTEGER PRIMARY KEY AUTOINCREMENT, complaint_id INTEGER NOT NULL, user_id INTEGER NOT NULL,
          created_at TEXT NOT NULL, UNIQUE(complaint_id,user_id),
          FOREIGN KEY(complaint_id) REFERENCES complaints(id), FOREIGN KEY(user_id) REFERENCES users(id)
        );
        CREATE TABLE IF NOT EXISTS updates(
          id INTEGER PRIMARY KEY AUTOINCREMENT, complaint_id INTEGER NOT NULL, old_status TEXT,
          new_status TEXT NOT NULL, message TEXT DEFAULT '', actor TEXT NOT NULL, created_at TEXT NOT NULL,
          FOREIGN KEY(complaint_id) REFERENCES complaints(id)
        );
        CREATE INDEX IF NOT EXISTS idx_complaints_status ON complaints(status);
        CREATE INDEX IF NOT EXISTS idx_complaints_category ON complaints(category);
        """)
        # Demo admin is created only when no admin exists. Change credentials after first login.
        if not c.execute("SELECT id FROM users WHERE role='admin'").fetchone():
            c.execute("INSERT INTO users(name,email,password,role,created_at) VALUES(?,?,?,?,?)",
                      ("ROVEXA Administrator", os.getenv("ROVEXA_ADMIN_EMAIL","admin@rovexa.local"),
                       generate_password_hash(os.getenv("ROVEXA_ADMIN_PASSWORD","Admin@123")),
                       "admin", datetime.now().isoformat(timespec="seconds")))

def login_required(role=None):
    def deco(fn):
        @wraps(fn)
        def wrapped(*args, **kwargs):
            if not session.get("user_id"):
                flash("Please sign in to continue.", "warning")
                return redirect(url_for("login", role=role or "citizen"))
            if role and session.get("role") != role:
                abort(403)
            return fn(*args, **kwargs)
        return wrapped
    return deco

def save_image(field):
    f = request.files.get(field)
    if not f or not f.filename:
        return None
    ext = f.filename.rsplit(".",1)[-1].lower() if "." in f.filename else ""
    if ext not in ALLOWED:
        raise ValueError("Upload JPG, PNG or WEBP images only.")
    name = f"{uuid.uuid4().hex}.{ext}"
    f.save(UPLOAD_DIR / name)
    return name

@app.context_processor
def inject_globals():
    return {"current_user": session.get("name"), "current_role": session.get("role")}

@app.route("/")
def home():
    with db() as c:
        stats = {
            "total": c.execute("SELECT COUNT(*) FROM complaints").fetchone()[0],
            "resolved": c.execute("SELECT COUNT(*) FROM complaints WHERE status='Resolved'").fetchone()[0],
            "active": c.execute("SELECT COUNT(*) FROM complaints WHERE status NOT IN ('Resolved')").fetchone()[0],
            "support": c.execute("SELECT COUNT(*) FROM supports").fetchone()[0]
        }
    return render_template("landing.html", stats=stats)

@app.route("/register", methods=["GET","POST"])
def register():
    if request.method == "POST":
        name, email, password = request.form.get("name","").strip(), request.form.get("email","").strip().lower(), request.form.get("password","")
        if not name or not email or len(password) < 8:
            flash("Enter your name, a valid email and a password of at least 8 characters.", "danger")
        else:
            try:
                with db() as c:
                    c.execute("INSERT INTO users(name,email,password,role,created_at) VALUES(?,?,?,?,?)",
                              (name,email,generate_password_hash(password),"citizen",datetime.now().isoformat(timespec="seconds")))
                flash("Account created. You can now sign in.", "success")
                return redirect(url_for("login", role="citizen"))
            except sqlite3.IntegrityError:
                flash("An account with that email already exists.", "danger")
    return render_template("auth.html", mode="register", role="citizen")

@app.route("/login", methods=["GET","POST"])
def login():
    role = request.args.get("role", request.form.get("role","citizen"))
    if role not in ("citizen","admin"): role="citizen"
    if request.method == "POST":
        email = request.form.get("email","").strip().lower()
        with db() as c:
            user = c.execute("SELECT * FROM users WHERE email=? AND role=?", (email,role)).fetchone()
        if user and check_password_hash(user["password"], request.form.get("password","")):
            session.clear()
            session.update(user_id=user["id"], name=user["name"], role=user["role"])
            flash(f"Welcome back, {user['name'].split()[0]}.", "success")
            return redirect(url_for("admin_dashboard" if role=="admin" else "citizen_dashboard"))
        flash("Email or password is incorrect for this account type.", "danger")
    return render_template("auth.html", mode="login", role=role)

@app.route("/logout")
def logout():
    session.clear()
    flash("You have been signed out.", "info")
    return redirect(url_for("home"))

@app.route("/citizen")
@login_required("citizen")
def citizen_dashboard():
    with db() as c:
        rows = c.execute("SELECT *,(SELECT COUNT(*) FROM supports s WHERE s.complaint_id=complaints.id) supporters FROM complaints WHERE user_id=? ORDER BY created_at DESC LIMIT 6",(session["user_id"],)).fetchall()
        counts = c.execute("SELECT COUNT(*) total, SUM(status IN ('Submitted','Under Review')) pending, SUM(status='In Progress') progress, SUM(status='Resolved') resolved FROM complaints WHERE user_id=?",(session["user_id"],)).fetchone()
        nearby = c.execute("SELECT complaints.*,(SELECT COUNT(*) FROM supports s WHERE s.complaint_id=complaints.id) supporters FROM complaints ORDER BY created_at DESC LIMIT 5").fetchall()
    return render_template("citizen/dashboard.html", rows=rows, counts=counts, nearby=nearby)

@app.route("/report", methods=["GET","POST"])
@login_required("citizen")
def report():
    if request.method == "POST":
        title=request.form.get("title","").strip()
        category=request.form.get("category","")
        desc=request.form.get("description","").strip()
        severity=request.form.get("severity","Medium")
        location=request.form.get("location","").strip()
        lat=request.form.get("latitude") or None
        lon=request.form.get("longitude") or None
        if not all([title,category,desc,location]):
            flash("Please complete all required fields.", "danger")
            return render_template("citizen/report.html")
        try:
            photo=save_image("photo")
            code="RVX-"+datetime.now().strftime("%y%m%d")+"-"+uuid.uuid4().hex[:5].upper()
            now=datetime.now().isoformat(timespec="seconds")
            with db() as c:
                # Suggest nearby unresolved matching categories within ~250m.
                matches=[]
                if lat and lon:
                    candidates=c.execute("SELECT * FROM complaints WHERE category=? AND status!='Resolved' AND latitude IS NOT NULL AND longitude IS NOT NULL",(category,)).fetchall()
                    for x in candidates:
                        d=((float(x["latitude"])-float(lat))**2+(float(x["longitude"])-float(lon))**2)**0.5
                        if d < 0.0025: matches.append(x)
                if matches:
                    session["duplicate_ids"]=[x["id"] for x in matches[:3]]
                    session["pending_report"]={"title":title,"category":category,"description":desc,"severity":severity,"location":location,"latitude":lat,"longitude":lon,"photo":photo}
                    return redirect(url_for("duplicates"))
                c.execute("""INSERT INTO complaints(code,user_id,title,category,description,severity,location,latitude,longitude,photo,created_at,updated_at)
                VALUES(?,?,?,?,?,?,?,?,?,?,?,?)""",(code,session["user_id"],title,category,desc,severity,location,lat,lon,photo,now,now))
                cid=c.execute("SELECT last_insert_rowid()").fetchone()[0]
                c.execute("INSERT INTO updates(complaint_id,old_status,new_status,message,actor,created_at) VALUES(?,?,?,?,?,?)",(cid,None,"Submitted","Report submitted by citizen",session["name"],now))
            flash(f"Report submitted successfully. Complaint ID: {code}", "success")
            return redirect(url_for("complaint_detail",cid=cid))
        except ValueError as e:
            flash(str(e),"danger")
    return render_template("citizen/report.html")

@app.route("/duplicates", methods=["GET","POST"])
@login_required("citizen")
def duplicates():
    ids=session.get("duplicate_ids",[])
    if not ids: return redirect(url_for("report"))
    with db() as c:
        marks=",".join("?"*len(ids))
        matches=c.execute(f"SELECT complaints.*,(SELECT COUNT(*) FROM supports s WHERE s.complaint_id=complaints.id) supporters FROM complaints WHERE id IN ({marks})",ids).fetchall()
    if request.method=="POST":
        existing=request.form.get("existing_id")
        if existing:
            with db() as c:
                c.execute("INSERT OR IGNORE INTO supports(complaint_id,user_id,created_at) VALUES(?,?,?)",(existing,session["user_id"],datetime.now().isoformat(timespec="seconds")))
            session.pop("pending_report",None); session.pop("duplicate_ids",None)
            flash("You have supported the existing report. Thank you for contributing.","success")
            return redirect(url_for("issues"))
        data=session.pop("pending_report",None)
        if data:
            now=datetime.now().isoformat(timespec="seconds"); code="RVX-"+uuid.uuid4().hex[:9].upper()
            with db() as c:
                c.execute("""INSERT INTO complaints(code,user_id,title,category,description,severity,location,latitude,longitude,photo,created_at,updated_at)
                VALUES(?,?,?,?,?,?,?,?,?,?,?,?)""",(code,session["user_id"],data["title"],data["category"],data["description"],data["severity"],data["location"],data["latitude"],data["longitude"],data["photo"],now,now))
                cid=c.execute("SELECT last_insert_rowid()").fetchone()[0]
                c.execute("INSERT INTO updates(complaint_id,new_status,message,actor,created_at) VALUES(?,?,?,?,?)",(cid,"Submitted","Report submitted by citizen",session["name"],now))
            session.pop("duplicate_ids",None); flash("New report created.","success")
            return redirect(url_for("complaint_detail",cid=cid))
    return render_template("citizen/duplicates.html",matches=matches)

@app.route("/issues")
def issues():
    q=request.args.get("q","").strip(); status=request.args.get("status",""); category=request.args.get("category","")
    sql="SELECT complaints.*,(SELECT COUNT(*) FROM supports s WHERE s.complaint_id=complaints.id) supporters FROM complaints WHERE 1=1"
    args=[]
    if q: sql+=" AND (title LIKE ? OR code LIKE ? OR location LIKE ?)"; args += [f"%{q}%"]*3
    if status: sql+=" AND status=?"; args.append(status)
    if category: sql+=" AND category=?"; args.append(category)
    sql+=" ORDER BY created_at DESC"
    with db() as c: rows=c.execute(sql,args).fetchall()
    return render_template("citizen/issues.html",rows=rows,q=q,status=status,category=category)

@app.route("/complaint/<int:cid>")
def complaint_detail(cid):
    with db() as c:
        item=c.execute("SELECT complaints.*,users.name reporter,(SELECT COUNT(*) FROM supports s WHERE s.complaint_id=complaints.id) supporters FROM complaints JOIN users ON users.id=complaints.user_id WHERE complaints.id=?",(cid,)).fetchone()
        history=c.execute("SELECT * FROM updates WHERE complaint_id=? ORDER BY created_at",(cid,)).fetchall()
    if not item: abort(404)
    if session.get("role")=="citizen" and item["user_id"]!=session.get("user_id"):
        # Public complaint details omit reporter identity; ownership is checked only for private actions.
        pass
    return render_template("citizen/detail.html",item=item,history=history)

@app.route("/support/<int:cid>",methods=["POST"])
@login_required("citizen")
def support(cid):
    with db() as c:
        c.execute("INSERT OR IGNORE INTO supports(complaint_id,user_id,created_at) VALUES(?,?,?)",(cid,session["user_id"],datetime.now().isoformat(timespec="seconds")))
    flash("Your support has been recorded.","success")
    return redirect(request.referrer or url_for("issues"))

@app.route("/verify/<int:cid>",methods=["POST"])
@login_required("citizen")
def verify(cid):
    decision=request.form.get("decision")
    reason=request.form.get("reason","").strip()
    with db() as c:
        item=c.execute("SELECT * FROM complaints WHERE id=? AND user_id=?",(cid,session["user_id"])).fetchone()
        if not item or item["status"]!="Awaiting Verification": abort(403)
        now=datetime.now().isoformat(timespec="seconds")
        new="Resolved" if decision=="resolved" else "Reopened"
        msg="Citizen confirmed repair." if new=="Resolved" else (reason or "Citizen reported that the issue remains unresolved.")
        c.execute("UPDATE complaints SET status=?,updated_at=? WHERE id=?",(new,now,cid))
        c.execute("INSERT INTO updates(complaint_id,old_status,new_status,message,actor,created_at) VALUES(?,?,?,?,?,?)",(cid,item["status"],new,msg,session["name"],now))
    flash("Your verification response has been recorded.","success")
    return redirect(url_for("complaint_detail",cid=cid))

@app.route("/admin")
@login_required("admin")
def admin_dashboard():
    with db() as c:
        counts=c.execute("""SELECT COUNT(*) total,
          SUM(status IN ('Submitted','Under Review')) pending,
          SUM(severity='Critical' AND status!='Resolved') critical,
          SUM(status='In Progress') progress,SUM(status='Resolved') resolved,SUM(status='Reopened') reopened FROM complaints""").fetchone()
        rows=c.execute("SELECT complaints.*,(SELECT COUNT(*) FROM supports s WHERE s.complaint_id=complaints.id) supporters FROM complaints ORDER BY created_at DESC LIMIT 8").fetchall()
        categories=c.execute("SELECT category,COUNT(*) n FROM complaints GROUP BY category ORDER BY n DESC").fetchall()
    return render_template("admin/dashboard.html",counts=counts,rows=rows,categories=categories)

@app.route("/admin/complaints")
@login_required("admin")
def admin_complaints():
    q=request.args.get("q",""); status=request.args.get("status",""); severity=request.args.get("severity","")
    sql="SELECT complaints.*,users.name reporter,users.email email,(SELECT COUNT(*) FROM supports s WHERE s.complaint_id=complaints.id) supporters FROM complaints JOIN users ON users.id=complaints.user_id WHERE 1=1"
    args=[]
    if q: sql+=" AND (code LIKE ? OR title LIKE ? OR users.email LIKE ?)"; args += [f"%{q}%"]*3
    if status: sql+=" AND status=?"; args.append(status)
    if severity: sql+=" AND severity=?"; args.append(severity)
    sql+=" ORDER BY CASE severity WHEN 'Critical' THEN 1 WHEN 'High' THEN 2 WHEN 'Medium' THEN 3 ELSE 4 END, created_at DESC"
    with db() as c: rows=c.execute(sql,args).fetchall()
    return render_template("admin/complaints.html",rows=rows,q=q,status=status,severity=severity)

@app.route("/admin/complaint/<int:cid>",methods=["GET","POST"])
@login_required("admin")
def admin_detail(cid):
    if request.method=="POST":
        status=request.form.get("status"); severity=request.form.get("severity"); message=request.form.get("message","").strip()
        with db() as c:
            item=c.execute("SELECT * FROM complaints WHERE id=?",(cid,)).fetchone()
            if not item: abort(404)
            repair=item["repair_photo"]
            if request.form.get("upload_repair")=="yes":
                repair=save_image("repair_photo")
                if not repair: flash("Choose an after-repair photo.","danger"); return redirect(url_for("admin_detail",cid=cid))
                status="Awaiting Verification"
            now=datetime.now().isoformat(timespec="seconds")
            c.execute("UPDATE complaints SET status=?,severity=?,repair_photo=?,updated_at=? WHERE id=?",(status,severity,repair,now,cid))
            if status!=item["status"]:
                c.execute("INSERT INTO updates(complaint_id,old_status,new_status,message,actor,created_at) VALUES(?,?,?,?,?,?)",(cid,item["status"],status,message or "Status updated by administrator",session["name"],now))
        flash("Complaint updated successfully.","success")
        return redirect(url_for("admin_detail",cid=cid))
    with db() as c:
        item=c.execute("SELECT complaints.*,users.name reporter,users.email email FROM complaints JOIN users ON users.id=complaints.user_id WHERE complaints.id=?",(cid,)).fetchone()
        history=c.execute("SELECT * FROM updates WHERE complaint_id=? ORDER BY created_at",(cid,)).fetchall()
    if not item: abort(404)
    return render_template("admin/detail.html",item=item,history=history)

@app.route("/admin/analytics")
@login_required("admin")
def analytics():
    with db() as c:
        by_category=c.execute("SELECT category,COUNT(*) n FROM complaints GROUP BY category").fetchall()
        by_severity=c.execute("SELECT severity,COUNT(*) n FROM complaints GROUP BY severity").fetchall()
        by_status=c.execute("SELECT status,COUNT(*) n FROM complaints GROUP BY status").fetchall()
        monthly=c.execute("SELECT substr(created_at,1,7) month,COUNT(*) n FROM complaints GROUP BY month ORDER BY month").fetchall()
    return render_template("admin/analytics.html",by_category=by_category,by_severity=by_severity,by_status=by_status,monthly=monthly)

@app.route("/map")
def issue_map():
    with db() as c:
        rows=c.execute("SELECT id,code,title,category,severity,status,location,latitude,longitude FROM complaints WHERE latitude IS NOT NULL AND longitude IS NOT NULL").fetchall()
    return render_template("citizen/map.html",rows=rows)

@app.route("/uploads/<path:filename>")
def uploaded(filename):
    return send_from_directory(UPLOAD_DIR,filename)

@app.errorhandler(403)
def forbidden(e): return render_template("error.html",code=403,message="You do not have permission to access this page."),403
@app.errorhandler(404)
def missing(e): return render_template("error.html",code=404,message="The page or complaint could not be found."),404
@app.errorhandler(413)
def too_large(e): return redirect(request.referrer or url_for("report"))

init_db()
if __name__=="__main__":
    app.run(debug=os.getenv("FLASK_DEBUG","0")=="1")
