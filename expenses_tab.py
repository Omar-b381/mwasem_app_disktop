import customtkinter as ctk
from tkinter import ttk, messagebox
from datetime import datetime
import threading

class ExpensesTab:
    def __init__(self, parent_frame, supabase_client):
        self.main_frame = parent_frame
        self.supabase = supabase_client
        
        # --- ثوابت التصميم ---
        self.colors = {
            "card_bg": "#2b2b2b",       # لون خلفية الكروت
            "primary": "#1f6aa5",       # أزرق
            "success": "#27ae60",       # أخضر
            "danger": "#c0392b",        # أحمر
            "text_light": "#ecf0f1"
        }
        self.fonts = {
            "title": ctk.CTkFont(size=18, weight="bold"),
            "label": ctk.CTkFont(size=13),
            "input": ctk.CTkFont(size=13),
            "btn": ctk.CTkFont(size=14, weight="bold")
        }

        self.CATEGORIES = [
            "الكل", "رواتب وأجور", "إيجار", "كهرباء ومياه", "نقل ومشال",
            "صيانة وإصلاحات", "بوفيه وضيافة", "أدوات مكتبية ومطبوعات",
            "دعاية وإعلان", "نثريات", "خامات ومستلزمات تشغيل", "أخرى"
        ]
        
        # قوائم التواريخ
        current_year = datetime.now().year
        self.YEARS = ["الكل"] + [str(y) for y in range(current_year, current_year - 5, -1)]
        self.MONTHS = {
            "الكل": 0, "يناير": 1, "فبراير": 2, "مارس": 3, "أبريل": 4, "مايو": 5, "يونيو": 6,
            "يوليو": 7, "أغسطس": 8, "سبتمبر": 9, "أكتوبر": 10, "نوفمبر": 11, "ديسمبر": 12
        }

        # بيانات
        self.all_expenses_data = []

        # بناء الواجهة
        self._setup_tabs()
        
        # تحميل البيانات
        self.load_expenses()
        self.load_employees()

    def _setup_tabs(self):
        self.tabview = ctk.CTkTabview(self.main_frame)
        self.tabview.pack(fill="both", expand=True, padx=10, pady=10)
        
        self.tab_general = self.tabview.add("💸 المصروفات اليومية")
        self.tab_payroll = self.tabview.add("👷 الرواتب والموظفين")
        
        self._setup_general_tab()
        self._setup_payroll_tab()

    # =========================================================================
    # 1. تبويب المصروفات العامة (تصميم جديد)
    # =========================================================================
    def _setup_general_tab(self):
        self.tab_general.grid_columnconfigure(0, weight=1) # لوحة الإدخال
        self.tab_general.grid_columnconfigure(1, weight=3) # الجدول والفلاتر
        self.tab_general.grid_rowconfigure(0, weight=1)

        # --- (يمين) لوحة الإدخال (Input Card) ---
        input_card = ctk.CTkFrame(self.tab_general, fg_color=self.colors["card_bg"], corner_radius=15)
        input_card.grid(row=0, column=0, padx=10, pady=10, sticky="nsew")
        
        ctk.CTkLabel(input_card, text="📝 تسجيل مصروف", font=self.fonts["title"], text_color=self.colors["primary"]).pack(pady=20)

        # التاريخ
        ctk.CTkLabel(input_card, text="التاريخ:", font=self.fonts["label"]).pack(anchor="e", padx=15)
        self.entry_date = ctk.CTkEntry(input_card, justify="right", height=35)
        self.entry_date.pack(fill="x", padx=15, pady=(0, 10))
        self.entry_date.insert(0, datetime.now().strftime("%Y-%m-%d"))

        # البند
        ctk.CTkLabel(input_card, text="بند المصروف:", font=self.fonts["label"]).pack(anchor="e", padx=15)
        self.combo_cat = ctk.CTkComboBox(input_card, values=self.CATEGORIES[1:], state="readonly", justify="right", height=35, command=self.on_cat_change)
        self.combo_cat.pack(fill="x", padx=15, pady=(0, 10)); self.combo_cat.set("اختر البند...")
        
        self.entry_custom_cat = ctk.CTkEntry(input_card, placeholder_text="اكتب اسم البند...", justify="right", height=35)
        # (مخفي افتراضياً)

        # المبلغ
        ctk.CTkLabel(input_card, text="المبلغ:", font=self.fonts["label"]).pack(anchor="e", padx=15)
        self.entry_amount = ctk.CTkEntry(input_card, placeholder_text="0.00", justify="right", height=35, font=ctk.CTkFont(size=16, weight="bold"))
        self.entry_amount.pack(fill="x", padx=15, pady=(0, 10))

        # ملاحظات
        ctk.CTkLabel(input_card, text="التفاصيل:", font=self.fonts["label"]).pack(anchor="e", padx=15)
        self.entry_desc = ctk.CTkTextbox(input_card, height=80, font=self.fonts["input"])
        self.entry_desc.pack(fill="x", padx=15, pady=(0, 20))

        # أزرار الإجراءات
        ctk.CTkButton(input_card, text="💾 حفظ", command=self.add_expense, fg_color=self.colors["success"], height=40, font=self.fonts["btn"]).pack(fill="x", padx=15, pady=5)
        ctk.CTkButton(input_card, text="🗑️ حذف المحدد", command=self.delete_expense, fg_color=self.colors["danger"], height=40, font=self.fonts["btn"]).pack(fill="x", padx=15, pady=5)

        # --- (يسار) البيانات والفلاتر ---
        data_frame = ctk.CTkFrame(self.tab_general, fg_color="transparent")
        data_frame.grid(row=0, column=1, padx=5, pady=10, sticky="nsew")
        data_frame.grid_columnconfigure(0, weight=1)
        data_frame.grid_rowconfigure(1, weight=1)

        # 1. شريط الفلاتر (Filter Bar)
        filter_bar = ctk.CTkFrame(data_frame, fg_color=self.colors["card_bg"], corner_radius=10)
        filter_bar.grid(row=0, column=0, sticky="ew", padx=5, pady=(0, 10))
        
        # عناصر الفلترة
        ctk.CTkLabel(filter_bar, text="🔍 فلترة:", font=ctk.CTkFont(weight="bold")).pack(side="right", padx=10, pady=10)
        
        self.filter_search = ctk.CTkEntry(filter_bar, placeholder_text="بحث نصي...", width=150)
        self.filter_search.pack(side="right", padx=5)
        self.filter_search.bind("<KeyRelease>", self.apply_filters)

        self.filter_cat = ctk.CTkComboBox(filter_bar, values=self.CATEGORIES, width=120, command=self.apply_filters)
        self.filter_cat.pack(side="right", padx=5); self.filter_cat.set("الكل")

        self.filter_month = ctk.CTkComboBox(filter_bar, values=list(self.MONTHS.keys()), width=90, command=self.apply_filters)
        self.filter_month.pack(side="right", padx=5); self.filter_month.set("الكل")

        self.filter_year = ctk.CTkComboBox(filter_bar, values=self.YEARS, width=80, command=self.apply_filters)
        self.filter_year.pack(side="right", padx=5); self.filter_year.set("الكل")

        ctk.CTkButton(filter_bar, text="🔄 تحديث", width=60, command=self.load_expenses, fg_color="#444").pack(side="left", padx=10)

        # 2. الجدول (Treeview)
        tree_frame = ctk.CTkFrame(data_frame, fg_color="transparent")
        tree_frame.grid(row=1, column=0, sticky="nsew", padx=5)
        
        style = ttk.Style()
        style.configure("Exp.Treeview", rowheight=30, font=('Arial', 11))
        style.configure("Exp.Treeview.Heading", font=('Arial', 11, 'bold'))
        
        cols = ("id", "desc", "amount", "cat", "date")
        self.tree_exp = ttk.Treeview(tree_frame, columns=cols, show="headings", style="Exp.Treeview")
        self.tree_exp.heading("id", text="#"); self.tree_exp.column("id", width=50, anchor="center")
        self.tree_exp.heading("date", text="التاريخ"); self.tree_exp.column("date", width=100, anchor="center")
        self.tree_exp.heading("cat", text="البند"); self.tree_exp.column("cat", width=120, anchor="e")
        self.tree_exp.heading("amount", text="المبلغ"); self.tree_exp.column("amount", width=100, anchor="center")
        self.tree_exp.heading("desc", text="البيان"); self.tree_exp.column("desc", width=250, anchor="e")
        
        self.tree_exp.pack(fill="both", expand=True, side="left")
        sb = ttk.Scrollbar(tree_frame, orient="vertical", command=self.tree_exp.yview)
        self.tree_exp.configure(yscrollcommand=sb.set); sb.pack(fill="y", side="right")

        # 3. شريط الإجمالي (Footer)
        footer = ctk.CTkFrame(data_frame, fg_color=self.colors["card_bg"], height=50, corner_radius=10)
        footer.grid(row=2, column=0, sticky="ew", padx=5, pady=(10, 0))
        
        self.lbl_total_filtered = ctk.CTkLabel(footer, text="الإجمالي: 0.00 ج", font=ctk.CTkFont(size=20, weight="bold"), text_color="orange")
        self.lbl_total_filtered.pack(pady=10)

    # =========================================================================
    # 2. تبويب الرواتب (تصميم جديد)
    # =========================================================================
    def _setup_payroll_tab(self):
        self.tab_payroll.grid_columnconfigure(0, weight=1)
        self.tab_payroll.grid_columnconfigure(1, weight=2)
        self.tab_payroll.grid_rowconfigure(0, weight=1)

        # (يمين) دليل الموظفين
        emp_card = ctk.CTkFrame(self.tab_payroll, fg_color=self.colors["card_bg"], corner_radius=15)
        emp_card.grid(row=0, column=0, padx=10, pady=10, sticky="nsew")
        
        ctk.CTkLabel(emp_card, text="👨‍💼 الموظفين", font=self.fonts["title"], text_color=self.colors["primary"]).pack(pady=10)
        
        f_in = ctk.CTkFrame(emp_card, fg_color="transparent")
        f_in.pack(fill="x", padx=10)
        self.emp_name = ctk.CTkEntry(f_in, placeholder_text="الاسم"); self.emp_name.pack(fill="x", pady=5)
        self.emp_salary = ctk.CTkEntry(f_in, placeholder_text="الراتب الأساسي"); self.emp_salary.pack(fill="x", pady=5)
        self.emp_job = ctk.CTkEntry(f_in, placeholder_text="الوظيفة"); self.emp_job.pack(fill="x", pady=5)
        
        ctk.CTkButton(f_in, text="إضافة موظف", command=self.add_employee, fg_color=self.colors["primary"]).pack(fill="x", pady=10)
        
        self.tree_emp = ttk.Treeview(emp_card, columns=("id", "name", "salary"), show="headings")
        self.tree_emp.heading("name", text="الاسم"); self.tree_emp.column("name", width=100)
        self.tree_emp.heading("salary", text="الراتب"); self.tree_emp.column("salary", width=80)
        self.tree_emp.pack(fill="both", expand=True, padx=10, pady=10)
        
        ctk.CTkButton(emp_card, text="حذف موظف", command=self.delete_employee, fg_color=self.colors["danger"], height=25).pack(fill="x", padx=10, pady=10)

        # (يسار) حاسبة الرواتب
        pay_card = ctk.CTkFrame(self.tab_payroll, fg_color="transparent")
        pay_card.grid(row=0, column=1, padx=10, pady=10, sticky="nsew")
        
        # شريط الأدوات العلوي للحاسبة
        tools = ctk.CTkFrame(pay_card, fg_color=self.colors["card_bg"], corner_radius=10)
        tools.pack(fill="x", pady=(0, 10))
        
        ctk.CTkLabel(tools, text="إعداد كشف الرواتب", font=self.fonts["title"]).pack(side="right", padx=20, pady=15)
        
        # أدوات الإضافة للكشف
        add_tool = ctk.CTkFrame(tools, fg_color="transparent")
        add_tool.pack(fill="x", padx=10, pady=(0, 15))
        
        self.combo_emp_select = ctk.CTkComboBox(add_tool, values=[], justify="right", width=200)
        self.combo_emp_select.pack(side="right", padx=5); self.combo_emp_select.set("اختر موظف...")
        
        self.entry_bonus = ctk.CTkEntry(add_tool, placeholder_text="مكافأة (+)", width=90); self.entry_bonus.pack(side="right", padx=5)
        self.entry_deduct = ctk.CTkEntry(add_tool, placeholder_text="خصم (-)", width=90); self.entry_deduct.pack(side="right", padx=5)
        
        ctk.CTkButton(add_tool, text="⬇️ إضافة", command=self.add_to_payroll_sheet, width=80, fg_color=self.colors["success"]).pack(side="right", padx=10)

        # جدول الكشف
        self.tree_payroll = ttk.Treeview(pay_card, columns=("name", "base", "bonus", "deduct", "net"), show="headings", style="Exp.Treeview")
        self.tree_payroll.heading("name", text="الموظف"); self.tree_payroll.column("name", width=150)
        self.tree_payroll.heading("base", text="أساسي"); self.tree_payroll.column("base", width=80)
        self.tree_payroll.heading("bonus", text="مكافأة"); self.tree_payroll.column("bonus", width=70)
        self.tree_payroll.heading("deduct", text="خصم"); self.tree_payroll.column("deduct", width=70)
        self.tree_payroll.heading("net", text="الصافي"); self.tree_payroll.column("net", width=100)
        self.tree_payroll.pack(fill="both", expand=True)

        # الفوتر
        footer = ctk.CTkFrame(pay_card, fg_color=self.colors["card_bg"], height=60, corner_radius=10)
        footer.pack(fill="x", pady=10)
        
        self.lbl_payroll_total = ctk.CTkLabel(footer, text="إجمالي الكشف: 0.00 ج", font=ctk.CTkFont(size=20, weight="bold"), text_color="orange")
        self.lbl_payroll_total.pack(side="right", padx=20, pady=15)
        
        ctk.CTkButton(footer, text="✅ ترحيل للمصروفات", command=self.post_payroll_to_expenses, fg_color=self.colors["success"], width=150).pack(side="left", padx=20)
        ctk.CTkButton(footer, text="مسح", command=self.clear_payroll_sheet, fg_color=self.colors["danger"], width=80).pack(side="left")

        self.current_payroll_data = []

    # =========================================================================
    # Logic Functions
    # =========================================================================
    
    def on_cat_change(self, choice):
        if choice == "أخرى": self.entry_custom_cat.pack(fill="x", padx=15, pady=(0, 10), after=self.combo_cat); self.entry_custom_cat.focus()
        else: self.entry_custom_cat.pack_forget()

    def add_expense(self):
        d=self.entry_date.get(); c=self.combo_cat.get(); a=self.entry_amount.get(); desc=self.entry_desc.get("1.0", "end").strip()
        if c=="أخرى": c=self.entry_custom_cat.get().strip()
        
        if not a or c in ["", "اختر البند..."]:
            messagebox.showwarning("", "أكمل البيانات (البند والمبلغ)")
            return
        
        def task():
            try:
                self.supabase.table('expenses').insert({"expense_date":d, "category":c, "amount":float(a), "description":desc}).execute()
                self.main_frame.after(0, lambda:[self.load_expenses(), messagebox.showinfo("","تم الحفظ")])
            except Exception as e: print(e)
        threading.Thread(target=task, daemon=True).start()

    def load_expenses(self):
        # تفريغ الجدول
        for i in self.tree_exp.get_children(): self.tree_exp.delete(i)
        
        def task():
            try:
                res = self.supabase.table('expenses').select("*").order('expense_date', desc=True).limit(500).execute()
                self.all_expenses_data = res.data # حفظ البيانات محلياً للفلترة
                self.main_frame.after(0, lambda: self.apply_filters())
            except Exception as e: print(e)
        threading.Thread(target=task, daemon=True).start()

    def apply_filters(self, event=None):
        """تطبيق الفلترة محلياً على البيانات المحملة"""
        query = self.filter_search.get().lower()
        cat = self.filter_cat.get()
        year = self.filter_year.get()
        month_idx = self.MONTHS.get(self.filter_month.get(), 0)

        # مسح الجدول
        for i in self.tree_exp.get_children(): self.tree_exp.delete(i)
        
        total = 0
        for item in self.all_expenses_data:
            try:
                dt = datetime.strptime(item['expense_date'], "%Y-%m-%d")
                
                # شروط الفلترة
                if cat != "الكل" and item['category'] != cat: continue
                if year != "الكل" and str(dt.year) != year: continue
                if month_idx != 0 and dt.month != month_idx: continue
                if query and (query not in item['category'].lower() and query not in str(item['description']).lower()): continue
                
                # إضافة للجدول
                val = (item['id'], item['description'], f"{item['amount']:,.2f}", item['category'], item['expense_date'])
                self.tree_exp.insert("", "end", values=val)
                total += float(item['amount'])
            except: pass
            
        self.lbl_total_filtered.configure(text=f"الإجمالي: {total:,.2f} ج")

    def delete_expense(self):
        sel = self.tree_exp.selection()
        if not sel: return
        id = self.tree_exp.item(sel[0])['values'][0]
        if messagebox.askyesno("","حذف؟"):
            threading.Thread(target=lambda: [self.supabase.table('expenses').delete().eq('id', id).execute(), self.load_expenses()], daemon=True).start()

    # --- Payroll Logic ---
    def add_employee(self):
        name = self.emp_name.get(); sal = self.emp_salary.get(); job = self.emp_job.get()
        if not name: return
        threading.Thread(target=lambda: [self.supabase.table('employees').insert({"name":name, "base_salary":float(sal or 0), "job_title":job}).execute(), self.main_frame.after(0, self.load_employees)], daemon=True).start()

    def load_employees(self):
        for i in self.tree_emp.get_children(): self.tree_emp.delete(i)
        def task():
            try:
                res = self.supabase.table('employees').select("*").execute()
                names = []
                for r in res.data:
                    self.tree_emp.insert("", "end", values=(r['id'], r['name'], r['base_salary']))
                    names.append(f"{r['name']} ({r['base_salary']})")
                self.combo_emp_select.configure(values=names)
            except: pass
        threading.Thread(target=task, daemon=True).start()

    def delete_employee(self):
        # المنطق المبسط: حذف بالاسم والراتب من الصف المختار (لأننا لم نظهر ID)
        sel = self.tree_emp.selection()
        if not sel: return
        # ملاحظة: في الكود الحقيقي يفضل استخدام ID مخفي. هنا سنعيد تحميل القائمة فقط.
        # للتسهيل: سنفترض أن المستخدم اختار الصف الصحيح ونحذف بناءً على تطابق البيانات (أو يفضل إضافة ID للجدول)
        # سأضيف ID للجدول (تمت إضافته في values) -> values=(id, name, salary)
        # في Treeview العرض، العمود الأول هو Name. لكن values[0] هو ID.
        # دعنا نتأكد من ترتيب الـ values في الـ insert
        # self.tree_emp.insert("", "end", values=(r['id'], r['name'], r['base_salary']))
        
        id = self.tree_emp.item(sel[0])['values'][0]
        if messagebox.askyesno("","حذف الموظف؟"):
             threading.Thread(target=lambda: [self.supabase.table('employees').delete().eq('id', id).execute(), self.main_frame.after(0, self.load_employees)], daemon=True).start()

    def add_to_payroll_sheet(self):
        sel = self.combo_emp_select.get()
        if "..." in sel: return
        name = sel.split(" (")[0]
        base = float(sel.split(" (")[1].replace(")",""))
        bonus = float(self.entry_bonus.get() or 0)
        deduct = float(self.entry_deduct.get() or 0)
        net = base + bonus - deduct
        
        self.current_payroll_data.append({"name": name, "net": net})
        self.tree_payroll.insert("", "end", values=(name, base, bonus, deduct, net))
        
        total = sum(x['net'] for x in self.current_payroll_data)
        self.lbl_payroll_total.configure(text=f"الإجمالي: {total:,.2f} ج")
        self.entry_bonus.delete(0,'end'); self.entry_deduct.delete(0,'end')

    def clear_payroll_sheet(self):
        self.current_payroll_data = []
        for i in self.tree_payroll.get_children(): self.tree_payroll.delete(i)
        self.lbl_payroll_total.configure(text="الإجمالي: 0.00 ج")

    def post_payroll_to_expenses(self):
        if not self.current_payroll_data: return
        total = sum(x['net'] for x in self.current_payroll_data)
        desc = f"رواتب {datetime.now().strftime('%B %Y')} - عدد {len(self.current_payroll_data)}"
        
        if messagebox.askyesno("ترحيل", f"ترحيل مبلغ {total:,.2f} ج للمصروفات؟"):
            threading.Thread(target=lambda: [
                self.supabase.table('expenses').insert({"expense_date": datetime.now().strftime("%Y-%m-%d"), "category": "رواتب وأجور", "amount": total, "description": desc}).execute(),
                self.main_frame.after(0, lambda: [self.clear_payroll_sheet(), self.load_expenses(), messagebox.showinfo("","تم الترحيل")])
            ], daemon=True).start()