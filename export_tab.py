import customtkinter as ctk
from tkinter import messagebox
import os
import sys
import re
from datetime import datetime
from weasyprint import HTML
import threading

class ExportTab:
    def __init__(self, parent_frame, supabase_client, app_instance):
        self.frame = parent_frame
        self.supabase = supabase_client
        self.app = app_instance

        if getattr(sys, 'frozen', False):
            self.base_path = sys._MEIPASS
        else:
            self.base_path = os.path.dirname(os.path.abspath(sys.argv[0]))

        self._setup_ui()

    def _setup_ui(self):
        self.frame.grid_columnconfigure(0, weight=1)
        self.frame.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(
            self.frame,
            text="إدارة الفواتير المحفوظة (تصدير PDF)",
            font=ctk.CTkFont(size=20, weight="bold")
        ).grid(row=0, column=0, columnspan=2, padx=20, pady=20)

        # --- تم حذف زر تصدير كل الفواتير من هنا ---

        ctk.CTkLabel(
            self.frame, 
            text="تصدير آخر عدد معين:",
            font=ctk.CTkFont(size=14)
        ).grid(row=3, column=1, padx=20, sticky="e")

        self.export_n_entry = ctk.CTkEntry(
            self.frame,
            placeholder_text="العدد (مثال: 5)",
            justify='right',
            height=40
        )
        self.export_n_entry.grid(row=4, column=1, padx=(10, 20), pady=5, sticky="ew")

        self.export_n_button = ctk.CTkButton(
            self.frame,
            text="طباعة آخر (N) فواتير",
            command=self.export_last_n_invoices_to_pdf,
            height=40
        )
        self.export_n_button.grid(row=4, column=0, padx=(20, 10), pady=5, sticky="ew")

        ctk.CTkLabel(self.frame, text="-" * 60).grid(row=5, column=0, columnspan=2, pady=5)

        ctk.CTkLabel(
            self.frame,
            text="تصدير قائمة محددة (IDs):",
            font=ctk.CTkFont(size=14, weight="bold")
        ).grid(row=6, column=0, columnspan=2, pady=(10, 0))

        self.export_list_entry = ctk.CTkEntry(
            self.frame,
            placeholder_text="مثال: 225, 223, 98",
            justify='right',
            height=40
        )
        self.export_list_entry.grid(row=8, column=0, columnspan=2, padx=20, pady=5, sticky="ew")

        self.export_list_button = ctk.CTkButton(
            self.frame,
            text="🖨️ طباعة القائمة المحددة",
            command=self.export_specific_list,
            height=40,
            fg_color="#6A1B9A",
            hover_color="#4A148C"
        )
        self.export_list_button.grid(row=9, column=0, columnspan=2, padx=20, pady=5, sticky="ew")

        ctk.CTkLabel(self.frame, text="-" * 60).grid(row=10, column=0, columnspan=2, pady=5)

        self.export_single_entry = ctk.CTkEntry(
            self.frame,
            placeholder_text="رقم الفاتورة أو اسم العميل...",
            justify='right',
            height=40
        )
        self.export_single_entry.grid(row=12, column=0, columnspan=2, padx=20, pady=5, sticky="ew")

        self.export_single_button = ctk.CTkButton(
            self.frame,
            text="🔍 بحث وطباعة",
            command=self.export_single_invoice,
            height=40,
            fg_color="teal",
            hover_color="darkcyan"
        )
        self.export_single_button.grid(row=13, column=0, columnspan=2, padx=20, pady=(5, 10), sticky="ew")

        self.status_label = ctk.CTkLabel(
            self.frame,
            text="",
            font=ctk.CTkFont(size=16)
        )
        self.status_label.grid(row=14, column=0, columnspan=2, padx=20, pady=20)

        # تحديث قائمة الأزرار للتحكم في الحالة
        self.buttons = [
            self.export_n_button,
            self.export_list_button,
            self.export_single_button
        ]

    def _toggle_buttons(self, state="normal"):
        for btn in self.buttons:
            btn.configure(state=state)

    def _update_status(self, text, color):
        def update():
            self.status_label.configure(text=text, text_color=color)
        self.frame.after(0, update)

    def _ask_to_update_status(self):
        return messagebox.askyesno(
            "تحديث الحالة", 
            "هل تريد تغيير حالة الفواتير المطبوعة إلى 'التعبئة'؟"
        )

    def _fetch_invoice_data_list(self, query_builder):
        try:
            response = query_builder.execute()
            invoices = response.data
            if not invoices:
                return []

            invoice_data_list = []
            for inv in invoices:
                invoice_data_list.append({
                    "invoice_id": inv.get('invoice_id'),
                    "customer_name": inv.get('customer_name'),
                    "customer_phone": inv.get('customer_phone'),
                    "customer_phone_2": inv.get('customer_phone_2'),
                    "customer_address": inv.get('customer_address'),
                    "invoice_date": inv.get('invoice_date'),
                    "notes": inv.get('notes'),
                    "sub_total": float(inv.get('sub_total', 0) or 0),
                    "discount_amount": float(inv.get('discount_amount', 0) or 0),
                    "shipping_cost": float(inv.get('shipping_cost', 0) or 0),
                    "final_total": float(inv.get('final_total', 0) or 0),
                    "items_data": inv.get('invoice_items', [])
                })
            return invoice_data_list
        except Exception as e:
            self._update_status(f"خطأ في جلب البيانات: {e}", "red")
            return None

    def _populate_invoice_html(self, html_template: str, invoice_data: dict):
        html = html_template
        items_rows_html = "".join([
            f"<tr><td>{item.get('product_name', '')}</td>"
            f"<td>{item.get('details', '')}</td>"
            f"<td>{float(item.get('sub_total', 0)):.2f} ج</td></tr>"
            for item in invoice_data["items_data"]
        ])

        date_str = invoice_data.get("invoice_date", "")
        if date_str:
            try:
                date_obj = datetime.fromisoformat(date_str.replace('Z', '+00:00'))
                date_str = date_obj.strftime("%Y-%m-%d")
            except:
                date_str = str(date_str).split('T')[0]

        phone_1 = invoice_data.get("customer_phone") or ""
        phone_2 = invoice_data.get("customer_phone_2") or ""
        
        phone_display = phone_1
        if phone_1 and phone_2:
            phone_display = f"{phone_1} / {phone_2}"
        elif phone_2:
            phone_display = phone_2

        replacements = {
            "{{invoice_id}}": str(invoice_data.get("invoice_id", "N/A")),
            "{{invoice_date}}": date_str,
            "{{customer_name}}": invoice_data.get("customer_name", ""),
            "{{customer_phone}}": phone_display,
            "{{customer_address}}": invoice_data.get("customer_address", ""),
            "{{items_table_rows}}": items_rows_html,
            "{{sub_total}}": f'{invoice_data.get("sub_total", 0):.2f} ج',
            "{{final_total}}": f'{invoice_data.get("final_total", 0):.2f} ج',
        }

        for key, value in replacements.items():
            html = html.replace(key, str(value))

        disc_shipping_html = ""
        if invoice_data["discount_amount"] > 0:
            disc_shipping_html += f'<tr class="summary"><td>خصم:</td><td>- {invoice_data["discount_amount"]:.2f} ج</td></tr>'
        if invoice_data["shipping_cost"] > 0:
            disc_shipping_html += f'<tr class="summary"><td>شحن:</td><td>+ {invoice_data["shipping_cost"]:.2f} ج</td></tr>'
        html = html.replace("{{discount_section}}", disc_shipping_html)

        notes = (invoice_data.get("notes") or "").strip()
        notes_html = f'<div class="notes-section"><p><strong>📝 ملاحظات:</strong> {notes}</p></div>' if notes else ""
        html = html.replace("{{notes_section}}", notes_html)

        return html

    def _combine_invoices_to_html(self, invoice_list):
        try:
            template_path = os.path.join(self.base_path, "template.html")
            with open(template_path, 'r', encoding='utf-8') as f:
                full_template = f.read()
        except Exception as e:
            self._update_status(f"خطأ قراءة القالب: {e}", "red")
            return None

        body_match = re.search(r'<body[^>]*>(.*?)</body>', full_template, re.DOTALL | re.IGNORECASE)
        if not body_match: return None
        
        body_template = body_match.group(1)
        pages = []
        for i, inv in enumerate(invoice_list):
            pages.append(self._populate_invoice_html(body_template, inv))
            if i < len(invoice_list) - 1:
                pages.append('<div style="page-break-after: always;"></div>')

        new_body = "<body>" + "".join(pages) + "</body>"
        return re.sub(r'<body[^>]*>.*?</body>', new_body, full_template, flags=re.DOTALL | re.IGNORECASE)

    def _generate_pdf(self, html_content, filename):
        try:
            HTML(string=html_content, base_url=self.base_path).write_pdf(filename)
            return True
        except Exception as e:
            self._update_status(f"خطأ توليد PDF: {e}", "red")
            return False

    def _update_status_to_packing(self, invoice_data_list):
        if not invoice_data_list: return
        ids = [item['invoice_id'] for item in invoice_data_list]
        try:
            self.supabase.table('invoices').update({'status': 'التعبئة'}).in_('invoice_id', ids).execute()
        except Exception as e:
            print(f"Error updating status: {e}")

    def _export_task(self, query_builder, filename, reverse_results=False, should_update_status=False):
        self._toggle_buttons(state="disabled")
        self._update_status("جاري العمل...", "white")

        data = self._fetch_invoice_data_list(query_builder)
        if not data:
            self._update_status("لا توجد بيانات.", "orange")
            self._toggle_buttons(state="normal")
            return

        if reverse_results: data.reverse()

        html = self._combine_invoices_to_html(data)
        if html and self._generate_pdf(html, filename):
            msg = f"✅ تم الحفظ: {filename}"
            if should_update_status:
                self._update_status_to_packing(data)
                msg += " (تم تحديث الحالة)"
            self._update_status(msg, "green")
            try: os.startfile(os.path.abspath(filename))
            except: pass

        self._toggle_buttons(state="normal")

    def _run_export_threaded(self, query_builder, filename, reverse_results=False):
        should_update = self._ask_to_update_status()
        task = lambda: self._export_task(query_builder, filename, reverse_results, should_update)
        threading.Thread(target=task, daemon=True).start()

    # --- Actions ---
    
    # تم حذف دالة export_all_invoices_to_pdf من هنا

    def export_last_n_invoices_to_pdf(self):
        try:
            n = int(self.export_n_entry.get())
            if n <= 0: raise ValueError
            query = self.supabase.table('invoices').select('*, customer_phone_2, invoice_items(*)').order("invoice_id", desc=True).limit(n)
            self._run_export_threaded(query, f"تصدير_آخر_{n}_فواتير.pdf", reverse_results=True)
        except: self._update_status("رقم غير صحيح", "red")

    def export_single_invoice(self):
        key = self.export_single_entry.get().strip()
        if not key: return
        query = self.supabase.table('invoices').select('*, customer_phone_2, invoice_items(*)')
        if key.isdigit(): query = query.eq("invoice_id", int(key))
        else: query = query.ilike("customer_name", f'%{key}%')
        self._run_export_threaded(query, f"تصدير_بحث_{key}.pdf")

    def export_specific_list(self):
        raw = self.export_list_entry.get().strip()
        if not raw: return
        try:
            ids = [int(s) for s in re.split(r'[,\s]+', raw) if s.strip().isdigit()]
            if not ids: raise ValueError
            query = self.supabase.table('invoices').select('*, customer_phone_2, invoice_items(*)').in_('invoice_id', ids).order("invoice_id", desc=False)
            self._run_export_threaded(query, f"تصدير_قائمة_{len(ids)}_فواتير.pdf")
        except: self._update_status("أرقام غير صحيحة", "red")