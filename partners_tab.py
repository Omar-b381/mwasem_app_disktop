import customtkinter as ctk
from tkinter import ttk, messagebox
from datetime import datetime
import threading

class PartnersTab:
    def __init__(self, parent_frame, supabase_client):
        self.frame = parent_frame
        self.supabase = supabase_client
        
        self.current_partners = [] # قائمة مؤقتة للشركاء في العملية الحالية
        
        self._setup_ui()
        self.load_history()

    def _setup_ui(self):
        self.frame.grid_columnconfigure(0, weight=1)
        self.frame.grid_columnconfigure(1, weight=1)
        self.frame.grid_rowconfigure(0, weight=1)

        # --- 1. القسم الأيمن: حاسبة التوزيع ---
        calc_frame = ctk.CTkFrame(self.frame)
        calc_frame.grid(row=0, column=0, padx=10, pady=10, sticky="nsew")
        
        ctk.CTkLabel(calc_frame, text="💰 توزيع الأرباح / الأنصبة", font=ctk.CTkFont(size=18, weight="bold")).pack(pady=10)

        # بيانات العملية
        f1 = ctk.CTkFrame(calc_frame, fg_color="transparent")
        f1.pack(fill="x", padx=10)
        
        self.entry_date = ctk.CTkEntry(f1, placeholder_text="التاريخ"); self.entry_date.pack(side="right", padx=5)
        self.entry_date.insert(0, datetime.now().strftime("%Y-%m-%d"))
        
        self.entry_total = ctk.CTkEntry(f1, placeholder_text="المبلغ الإجمالي للتوزيع"); self.entry_total.pack(side="right", padx=5, fill="x", expand=True)

        # إضافة شريك
        f2 = ctk.CTkFrame(calc_frame, border_width=1, border_color="gray")
        f2.pack(fill="x", padx=10, pady=15)
        ctk.CTkLabel(f2, text="إضافة شريك للقائمة:", font=ctk.CTkFont(size=12)).pack(pady=5)
        
        self.entry_p_name = ctk.CTkEntry(f2, placeholder_text="اسم الشريك"); self.entry_p_name.pack(side="right", padx=5, pady=5)
        self.entry_p_percent = ctk.CTkEntry(f2, placeholder_text="النسبة % (مثال: 50)", width=80); self.entry_p_percent.pack(side="right", padx=5, pady=5)
        ctk.CTkButton(f2, text="⬇️ إضافة", width=60, command=self.add_partner_to_list).pack(side="right", padx=5, pady=5)

        # جدول الشركاء الحاليين
        self.tree_current = ttk.Treeview(calc_frame, columns=("name", "perc", "amount"), show="headings", height=8)
        self.tree_current.heading("name", text="الشريك"); self.tree_current.column("name", width=150)
        self.tree_current.heading("perc", text="النسبة %"); self.tree_current.column("perc", width=80)
        self.tree_current.heading("amount", text="النصيب (ج)"); self.tree_current.column("amount", width=100)
        self.tree_current.pack(fill="both", expand=True, padx=10, pady=5)

        # أزرار التحكم
        btn_frame = ctk.CTkFrame(calc_frame, fg_color="transparent")
        btn_frame.pack(fill="x", padx=10, pady=10)
        ctk.CTkButton(btn_frame, text="🧮 احسب التوزيع", command=self.calculate_shares, fg_color="#f39c12", text_color="black").pack(side="right", padx=5)
        ctk.CTkButton(btn_frame, text="💾 حفظ العملية", command=self.save_distribution, fg_color="green").pack(side="right", padx=5)
        ctk.CTkButton(btn_frame, text="مسح", command=self.clear_current, fg_color="red", width=60).pack(side="left", padx=5)

        # --- 2. القسم الأيسر: سجل العمليات السابقة ---
        history_frame = ctk.CTkFrame(self.frame)
        history_frame.grid(row=0, column=1, padx=10, pady=10, sticky="nsew")
        
        ctk.CTkLabel(history_frame, text="سجل التوزيعات السابق", font=ctk.CTkFont(size=16, weight="bold")).pack(pady=10)
        
        ctk.CTkButton(history_frame, text="🔄 تحديث السجل", command=self.load_history, height=25).pack(pady=5)

        self.tree_history = ttk.Treeview(history_frame, columns=("id", "date", "total"), show="headings")
        self.tree_history.heading("id", text="#"); self.tree_history.column("id", width=50)
        self.tree_history.heading("date", text="التاريخ"); self.tree_history.column("date", width=100)
        self.tree_history.heading("total", text="الإجمالي"); self.tree_history.column("total", width=100)
        self.tree_history.pack(fill="both", expand=True, padx=10, pady=5)
        
        # عند الضغط على صف، نعرض التفاصيل
        self.tree_history.bind("<<TreeviewSelect>>", self.on_history_select)
        
        self.lbl_details = ctk.CTkTextbox(history_frame, height=150, state="disabled")
        self.lbl_details.pack(fill="x", padx=10, pady=10)

    # ---------------------------------------------------------
    # المنطق (Logic)
    # ---------------------------------------------------------

    def add_partner_to_list(self):
        name = self.entry_p_name.get()
        perc = self.entry_p_percent.get()
        
        if not name or not perc:
            messagebox.showwarning("تنبيه", "أدخل الاسم والنسبة")
            return
        
        try:
            perc_val = float(perc)
            self.current_partners.append({"name": name, "perc": perc_val, "amount": 0.0})
            self._refresh_current_tree()
            self.entry_p_name.delete(0, 'end'); self.entry_p_percent.delete(0, 'end')
        except ValueError:
            messagebox.showerror("خطأ", "النسبة يجب أن تكون رقماً")

    def _refresh_current_tree(self):
        for i in self.tree_current.get_children(): self.tree_current.delete(i)
        for p in self.current_partners:
            self.tree_current.insert("", "end", values=(p['name'], f"{p['perc']}%", f"{p['amount']:,.2f}"))

    def calculate_shares(self):
        try:
            total_str = self.entry_total.get()
            if not total_str: return
            total = float(total_str)
            
            # التحقق من مجموع النسب (اختياري، يمكن أن يزيد أو ينقص عن 100% حسب نظامكم)
            total_perc = sum(p['perc'] for p in self.current_partners)
            if total_perc != 100:
                # تحذير غير مانع
                if not messagebox.askyesno("تنبيه", f"مجموع النسب هو {total_perc}% وليس 100%. هل تريد المتابعة؟"):
                    return

            for p in self.current_partners:
                # المعادلة: المبلغ * (النسبة / 100)
                p['amount'] = total * (p['perc'] / 100)
            
            self._refresh_current_tree()
            messagebox.showinfo("تم", "تم حساب الأنصبة بنجاح. اضغط حفظ لتسجيلها.")
            
        except ValueError:
            messagebox.showerror("خطأ", "تأكد من إدخال المبلغ الإجمالي بشكل صحيح")

    def save_distribution(self):
        if not self.current_partners: return
        
        total = self.entry_total.get()
        date = self.entry_date.get()
        
        def task():
            try:
                # 1. حفظ التوزيع الرئيسي
                res = self.supabase.table('distributions').insert({
                    "distribution_date": date,
                    "total_amount": float(total)
                }).execute()
                
                dist_id = res.data[0]['id']
                
                # 2. حفظ التفاصيل
                items = []
                for p in self.current_partners:
                    items.append({
                        "distribution_id": dist_id,
                        "partner_name": p['name'],
                        "share_percentage": p['perc'],
                        "share_amount": p['amount']
                    })
                self.supabase.table('distribution_items').insert(items).execute()
                
                self.frame.after(0, lambda: [
                    messagebox.showinfo("نجاح", f"تم حفظ عملية التوزيع رقم {dist_id}"),
                    self.clear_current(),
                    self.load_history()
                ])
            except Exception as e:
                print(e)
        threading.Thread(target=task, daemon=True).start()

    def load_history(self):
        for i in self.tree_history.get_children(): self.tree_history.delete(i)
        def task():
            try:
                res = self.supabase.table('distributions').select("*").order('id', desc=True).execute()
                for r in res.data:
                    self.tree_history.insert("", "end", values=(r['id'], r['distribution_date'], r['total_amount']), iid=str(r['id']))
            except: pass
        threading.Thread(target=task, daemon=True).start()

    def on_history_select(self, e):
        sel = self.tree_history.selection()
        if not sel: return
        dist_id = sel[0]
        
        def task():
            try:
                res = self.supabase.table('distribution_items').select("*").eq('distribution_id', dist_id).execute()
                txt = f"--- تفاصيل العملية {dist_id} ---\n"
                for item in res.data:
                    txt += f"• {item['partner_name']}: {item['share_amount']} ج ({item['share_percentage']}%)\n"
                
                self.frame.after(0, lambda: [
                    self.lbl_details.configure(state="normal"),
                    self.lbl_details.delete("1.0", "end"),
                    self.lbl_details.insert("1.0", txt),
                    self.lbl_details.configure(state="disabled")
                ])
            except: pass
        threading.Thread(target=task, daemon=True).start()

    def clear_current(self):
        self.current_partners = []
        self._refresh_current_tree()
        self.entry_total.delete(0, 'end')