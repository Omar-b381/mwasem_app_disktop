import customtkinter as ctk
from tkinter import ttk, messagebox
import tkinter as tk

# قائمة الحالات
SHIPPING_STATUSES = [
    "(جديد)",
    "تم تسليم الاوردر",
    "تم الارتجاع للبائع",
    "في الطريق للراسل",
    "تم الاستلام في المخزن",
    "تم الارتجاع للمخزن",
    "محاولة تشغيل",
    "جاري توصيل الاوردر",
    "في الطريق للمخزن",
    "Return Scaned",
    "شحنة مؤجلة",
    "قيد الانتظار",
    "ملغي",
    "التعبئة",
]

class TrackingTab:
    def __init__(self, parent_frame, supabase_client):
        self.frame = parent_frame
        self.supabase = supabase_client
        self.all_invoices = [] # لتخزين البيانات محلياً

        self._setup_ui()
        self.load_data() # تحميل البيانات عند الفتح

    def _setup_ui(self):
        self.frame.grid_columnconfigure(0, weight=1)
        self.frame.grid_rowconfigure(1, weight=1)

        # --- 1. شريط التحكم العلوي ---
        top_frame = ctk.CTkFrame(self.frame)
        top_frame.grid(row=0, column=0, padx=10, pady=10, sticky="ew")

        # زر تحديث
        ctk.CTkButton(top_frame, text="🔄 تحديث", command=self.load_data, width=80).pack(side="left", padx=5, pady=5)

        # فلتر الحالة
        ctk.CTkLabel(top_frame, text="فلتر بالحالة:").pack(side="right", padx=5)
        self.filter_combo = ctk.CTkComboBox(top_frame, values=["الكل"] + SHIPPING_STATUSES, command=self.apply_filters, state="readonly")
        self.filter_combo.set("الكل")
        self.filter_combo.pack(side="right", padx=5)

        # بحث نصي
        self.search_entry = ctk.CTkEntry(top_frame, placeholder_text="بحث برقم الفاتورة أو اسم العميل...", width=250, justify="right")
        self.search_entry.pack(side="right", padx=5)
        
        # (تعديل هام) البحث أثناء الكتابة وعند الضغط على Enter
        self.search_entry.bind("<KeyRelease>", self.apply_filters)
        self.search_entry.bind("<Return>", self.apply_filters)

        ctk.CTkButton(top_frame, text="بحث", command=self.apply_filters, width=60, fg_color="gray").pack(side="right", padx=2)

        # --- 2. جدول عرض البيانات ---
        table_frame = ctk.CTkFrame(self.frame)
        table_frame.grid(row=1, column=0, padx=10, pady=(0, 10), sticky="nsew")
        
        style = ttk.Style()
        style.theme_use("clam")
        style.configure("Treeview", background="#2b2b2b", foreground="white", fieldbackground="#2b2b2b", rowheight=30)
        style.map("Treeview", background=[("selected", "#1f6aa5")])
        style.configure("Treeview.Heading", background="#1a1a1a", foreground="white", font=('Arial', 10, 'bold'))

        columns = ("id", "customer", "phone", "total", "status", "date")
        self.tree = ttk.Treeview(table_frame, columns=columns, show="headings", selectmode="browse")
        
        self.tree.heading("id", text="رقم الفاتورة"); self.tree.column("id", width=80, anchor="center")
        self.tree.heading("customer", text="العميل"); self.tree.column("customer", width=150, anchor="e")
        self.tree.heading("phone", text="الهاتف"); self.tree.column("phone", width=100, anchor="center")
        self.tree.heading("total", text="الإجمالي"); self.tree.column("total", width=100, anchor="center")
        self.tree.heading("status", text="حالة الشحنة"); self.tree.column("status", width=150, anchor="center")
        self.tree.heading("date", text="التاريخ"); self.tree.column("date", width=120, anchor="center")

        scrollbar = ctk.CTkScrollbar(table_frame, orientation="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=scrollbar.set)
        self.tree.pack(side="left", fill="both", expand=True, padx=2, pady=2)
        scrollbar.pack(side="right", fill="y", padx=2, pady=2)

        self.tree.bind("<<TreeviewSelect>>", self.on_select_row)

        # --- 3. منطقة الإجراءات ---
        action_frame = ctk.CTkFrame(self.frame, height=80)
        action_frame.grid(row=2, column=0, padx=10, pady=10, sticky="ew")

        ctk.CTkLabel(action_frame, text="تغيير الحالة إلى:", font=ctk.CTkFont(size=14, weight="bold")).pack(side="right", padx=20, pady=20)
        self.status_combo = ctk.CTkComboBox(action_frame, values=SHIPPING_STATUSES, width=200, state="readonly")
        self.status_combo.pack(side="right", padx=10, pady=20)
        self.status_combo.set(SHIPPING_STATUSES[0])

        self.update_btn = ctk.CTkButton(action_frame, text="💾 حفظ الحالة", command=self.update_status, state="disabled", fg_color="#2e7d32")
        self.update_btn.pack(side="right", padx=10, pady=20)

        self.lbl_selected = ctk.CTkLabel(action_frame, text="لم يتم تحديد فاتورة", text_color="gray")
        self.lbl_selected.pack(side="left", padx=20)

    # ---------------------------------------------------------
    # Logic Methods
    # ---------------------------------------------------------
    def load_data(self):
        """جلب البيانات من Supabase"""
        try:
            response = self.supabase.table('invoices').select('*').order('invoice_id', desc=True).execute()
            self.all_invoices = response.data
            self.apply_filters()
        except Exception as e:
            messagebox.showerror("خطأ", f"فشل تحميل البيانات: {e}")

    def _normalize_text(self, text):
        """توحيد النصوص العربية لتسهيل البحث (إزالة الهمزات والتشكيل)"""
        if not text: return ""
        text = str(text)
        text = text.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا")
        text = text.replace("ة", "ه")
        text = text.replace("ى", "ي")
        return text.lower().strip()

    def apply_filters(self, _=None):
        """فلترة البيانات (بحث ذكي)"""
        search_txt = self._normalize_text(self.search_entry.get())
        status_filter = self.filter_combo.get()

        for item in self.tree.get_children():
            self.tree.delete(item)

        for inv in self.all_invoices:
            # تجهيز البيانات للمقارنة
            inv_id = str(inv['invoice_id'])
            raw_name = inv.get('customer_name') or ""
            cust_name_norm = self._normalize_text(raw_name) # الاسم بعد التوحيد
            
            # 1. التحقق من البحث (ID أو الاسم)
            # البحث يتم في الاسم الموحد لضمان العثور على "احمد" حتى لو كُتبت "أحمد"
            if search_txt and (search_txt not in inv_id and search_txt not in cust_name_norm):
                continue

            # 2. فلتر الحالة
            current_status = inv.get('status') or "(جديد)"
            if status_filter != "الكل" and current_status != status_filter:
                continue

            # عرض التاريخ بشكل نظيف
            display_date = inv['invoice_date'][:10] if inv.get('invoice_date') else ""
            
            self.tree.insert("", "end", values=(
                inv['invoice_id'],
                inv['customer_name'], # عرض الاسم الأصلي كما هو
                inv.get('customer_phone', ''),
                f"{inv['final_total']} ج",
                current_status,
                display_date
            ))

    def on_select_row(self, event):
        selected_items = self.tree.selection()
        if selected_items:
            item = self.tree.item(selected_items[0])
            vals = item['values']
            inv_id = vals[0]
            curr_status = vals[4]
            
            self.lbl_selected.configure(text=f"تم تحديد الفاتورة: #{inv_id}", text_color="white")
            self.update_btn.configure(state="normal")
            self.status_combo.set(curr_status)
        else:
            self.lbl_selected.configure(text="لم يتم تحديد فاتورة", text_color="gray")
            self.update_btn.configure(state="disabled")

    def update_status(self):
        selected_items = self.tree.selection()
        if not selected_items: return

        item = self.tree.item(selected_items[0])
        inv_id = item['values'][0]
        new_status = self.status_combo.get()

        try:
            self.supabase.table('invoices').update({'status': new_status}).eq('invoice_id', inv_id).execute()
            self.tree.set(selected_items[0], column="status", value=new_status)
            
            for inv in self.all_invoices:
                if str(inv['invoice_id']) == str(inv_id):
                    inv['status'] = new_status
                    break
            
            messagebox.showinfo("نجاح", f"تم تغيير الحالة إلى: {new_status}")
        except Exception as e:
            messagebox.showerror("خطأ", f"فشل التحديث: {e}")