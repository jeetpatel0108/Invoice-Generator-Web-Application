from reportlab.platypus import Image
from flask import Flask, render_template, request, send_file
import sqlite3
from datetime import date
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
import os

app = Flask(__name__)

output_folder = os.path.join(os.getcwd(), "generated_pdfs")
if not os.path.exists(output_folder):
    os.makedirs(output_folder)


# ADD THIS
app.config["UPLOAD_FOLDER"] = "static/uploads"

# Create folder if not exists
os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)

#database set up
def init_db():
    conn = sqlite3.connect("invoice.db")
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS invoices(
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                company_name TEXT,
                address TEXT,
                city TEXT,
                gst TEXT,
                date TEXT,
                phone TEXT,
                customer_name TEXT,
                authorized_signatory TEXT,
                company_image TEXT
                )
    """)
    
    cursor.execute("""
            CREATE TABLE IF NOT EXISTS items(
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                invoice_id INTEGER,
                name TEXT,
                qty INTEGER,
                price REAL
            )
    """)
    
    conn.commit()
    conn.close()

init_db()


#   NEW FUNCTION — Save Invoice to Database
def save_invoice_to_db(company_name, address, city, gst, date_val, phone,
                cus_name, auth, img_path, items):
    conn = sqlite3.connect("invoice.db")
    cursor = conn.cursor()

    cursor.execute("""
        INSERT INTO invoices
        (company_name, address, city, gst, date, phone, customer_name, authorized_signatory, company_image)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (company_name, address, city, gst, date_val, phone,
        cus_name, auth, img_path))

    invoice_id = cursor.lastrowid

    # Insert invoice items
    for n, q, p in items:
        if n.strip():
            cursor.execute(
                "INSERT INTO items (invoice_id, name, qty, price) VALUES (?, ?, ?, ?)",
                (invoice_id, n, int(q), float(p))
            )

    conn.commit()
    conn.close()

    return invoice_id



#   NEW FUNCTION — Get All Invoices
def get_all_invoices():
    conn = sqlite3.connect("invoice.db")
    cursor = conn.cursor()

    cursor.execute("""
        SELECT id, company_name, customer_name, date, phone 
        FROM invoices ORDER BY id DESC
    """)
    
    results = cursor.fetchall()
    conn.close()
    return results


# home page
@app.route("/")
def index():
    return render_template("index.html")

# create invoice route page
@app.route("/create", methods = ["GET", "POST"])
def create_invoice():
    if request.method == "POST":
        # form values
        company_name = request.form["company_name"]
        addr = request.form["address"]
        city = request.form["city"]
        gst = request.form["gst"]
        date_val = request.form["date"]
        phone = request.form["phone"]
        cus_name = request.form["customer_name"]
        auth = request.form["authorized"]
        
        #image upload
        img_file = request.files["company_image"]
        img_path = None
        if img_file and img_file.filename != "":
            img_path = os.path.join(app.config["UPLOAD_FOLDER"], img_file.filename)
            img_file.save(img_path)

        #items
        items_names = request.form.getlist("item_name[]")
        items_qtys = request.form.getlist("items_qty[]")
        item_prices = request.form.getlist("item_price[]")

        items_list = list(zip(items_names, items_qtys, item_prices))

        # USE NEW FUNCTION
        invoice_id = save_invoice_to_db(
            company_name, addr, city, gst, date_val, phone,
            cus_name, auth, img_path, items_list
        )

        return render_template("success.html",invoice_id = invoice_id)
    
    return render_template("create.html")

# download pdf
@app.route("/download/<int:invoice_id>")
def download(invoice_id):
    conn = sqlite3.connect("invoice.db")
    cursor = conn.cursor()

    cursor.execute("SELECT * FROM invoices WHERE id=?", (invoice_id,))
    invoice = cursor.fetchone()

    cursor.execute("SELECT name, qty, price FROM items WHERE invoice_id=?", (invoice_id,))
    items = cursor.fetchall()

    conn.close()

    # Prepare PDF
    file_name = os.path.join(output_folder, f"invoice_{invoice_id}.pdf")  # FIXED PATH
    pdf = SimpleDocTemplate(file_name, pagesize=A4)
    styles = getSampleStyleSheet()
    story = []

    # Company Logo (if exists)
    if invoice[9] and os.path.exists(invoice[9]):
        story.append(Image(invoice[9], width=120, height=60))
        story.append(Spacer(1, 10))

    # Company Details
    story.append(Paragraph(f"<b>{invoice[1]}</b>", styles["Title"]))
    story.append(Paragraph(invoice[2], styles["Normal"]))
    story.append(Paragraph(invoice[3], styles["Normal"]))
    story.append(Paragraph(f"GST Number: {invoice[4]}", styles["Normal"]))
    story.append(Paragraph(f"Phone: {invoice[6]}", styles["Normal"]))
    story.append(Spacer(1, 20))

    # Invoice + Customer 
    story.append(Paragraph(f"<b>Invoice Date:</b> {invoice[5]}", styles["Normal"]))
    story.append(Paragraph(f"<b>Customer:</b> {invoice[7]}", styles["Normal"]))
    story.append(Paragraph(f"<b>Authorized Signatory:</b> {invoice[8]}", styles["Normal"]))
    story.append(Spacer(1, 20))

    # Table
    table_data = [["Product", "Qty", "Price", "Total"]]
    total_sum = 0

    for name, qty, price in items:
        total = qty * price
        total_sum += total
        table_data.append([name, qty, price, total])

    table_data.append(["", "", "Grand Total", total_sum])

    table = Table(table_data)
    table.setStyle(TableStyle([
        ("BACKGROUND", (0,0), (-1,0), colors.lightgrey),
        ("GRID", (0,0), (-1,-1), 1, colors.black),
        ("FONTNAME", (0,0), (-1,0), "Helvetica-Bold")
    ]))

    story.append(table)
    story.append(Spacer(1, 20))
    story.append(Paragraph("Thank you for your business!", styles["Italic"]))

    pdf.build(story)

    return send_file(file_name, as_attachment=True)

# OPTIONAL — Invoices List Page (Uses new function)
@app.route("/invoices")
def invoices_list():
    all_data = get_all_invoices()
    return render_template("invoices.html", invoices=all_data)


if __name__ == "__main__":
    app.run(debug=True)
