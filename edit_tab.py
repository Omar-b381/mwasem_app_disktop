import customtkinter as ctk
from tkinter import messagebox
import re
import threading

class EditInvoiceTab:
    def __init__(self, parent_frame, supabase_client): 
        self.frame = parent_frame
        self.supabase = supabase_client
        
        self.products_dict = {} 
        self.product_names = [] 
        
        self.loaded_invoice = None
        self._setup_ui()
        self.load_products_from_db()

    def _setup_ui(self):
        self.frame.grid_columnconfigure(0, weight=1)
        self.frame.grid_columnconfigure(1, weight=1)
        self.frame.grid_rowconfigure(2, weight=1)

        # --- منطقة البحث ---
        search_frame = ctk.CTkFrame(self.frame)
        search_frame.grid(row=0, column=0, columnspan=2, padx=20, pady=15, sticky="ew")
        
        ctk.CTkLabel(search_frame, text="بحث (رقم الفاتورة / اسم العميل):", font=ctk.CTkFont(size=14, weight="bold")).pack(side="right", padx=10)
        self.search_entry = ctk.CTkEntry(search_frame, placeholder_text="مثال: 1025 أو اسم العميل...", width=250, justify="right")
        self.search_entry.pack(side="right", padx=5, pady=10)
        ctk.CTkButton(search_frame, text="🔍 بحث", command=self.search_invoice, width=80).pack(side="right", padx=5)

        # --- منطقة عرض التفاصيل ---
        self.info_text = ctk.CTkTextbox(self.frame, font=ctk.CTkFont(family="Courier New", size=14), state="disabled", wrap="none")
        self.info_text.grid(row=2, column=0, columnspan=2, padx=20, pady=10, sticky="nsew")
        
        try:
            self.info_text._textbox.tag_config("right", justify='right')
        except: pass

        # --- أزرار العمليات ---
        actions_frame = ctk.CTkFrame(self.frame)
        actions_frame.grid(row=3, column=0, columnspan=2, padx=20, pady=20, sticky="ew")
        actions_frame.grid_columnconfigure((0,1,2,3), weight=1)

        # الصف الأول من الأزرار
        ctk.CTkButton(actions_frame, text="➕ إضافة صنف", command=self.open_add_item_window, fg_color="#2e7d32").grid(row=0, column=3, padx=5, pady=5, sticky="ew")
        ctk.CTkButton(actions_frame, text="🗑️ حذف صنف", command=self.open_delete_item_window, fg_color="#c62828").grid(row=0, column=2, padx=5, pady=5, sticky="ew")
        ctk.CTkButton(actions_frame, text="💰 خصم وشحن", command=self.open_financials_window, fg_color="#f9a825", text_color="black").grid(row=0, column=1, padx=5, pady=5, sticky="ew")
        ctk.CTkButton(actions_frame, text="👤 تعديل العميل", command=self.open_customer_window, fg_color="#1565c0").grid(row=0, column=0, padx=5, pady=5, sticky="ew")

        # (جديد) الصف الثاني: زر تعديل الملاحظات
        ctk.CTkButton(
            actions_frame, 
            text="📝 تعديل ملاحظات الفاتورة", 
            command=self.open_notes_window, 
            fg_color="#555", 
            hover_color="#333"
        ).grid(row=1, column=0, columnspan=4, padx=5, pady=(5, 5), sticky="ew")

        # (جديد) الصف الثالث: زر تسجيل المرتجع
        ctk.CTkButton(
            actions_frame, 
            text="💸 تسجيل مرتجع / تالف", 
            command=self.open_refund_window, 
            fg_color="#ad1457", 
            hover_color="#880e4f"
        ).grid(row=2, column=0, columnspan=4, padx=5, pady=(5, 5), sticky="ew")

        # زر الإلغاء الكامل (تم التعديل: يقوم بتغيير الحالة إلى 'ملغي' بدلاً من الحذف النهائي)
        ctk.CTkButton(
            self.frame, 
            text="❌ إلغاء الفاتورة بالكامل (استرجاع للمخزون)", 
            command=self.delete_entire_invoice, # يستخدم الدالة المعدلة التي تلغي
            fg_color="#4a148c", 
            height=40
        ).grid(row=4, column=0, columnspan=2, padx=20, pady=(0, 20), sticky="ew")

        self.status_label = ctk.CTkLabel(self.frame, text="", font=ctk.CTkFont(size=14))
        self.status_label.grid(row=5, column=0, columnspan=2, pady=5)

    # ---------------------------------------------------------
    # دوال جلب المنتجات من DB
    # ---------------------------------------------------------
    def load_products_from_db(self):
        """جلب تعريفات المنتجات والأحجام من قاعدة البيانات (لضمان عمل الإضافة)"""
        def fetch_task():
            try:
                r_defs = self.supabase.table('product_definitions').select('name, type').eq('is_active', True).execute()
                r_vars = self.supabase.table('product_variants').select('product_name, variant_name, price').execute()
                
                temp_dict = {item['name']: {"name": item['name'], "type": item['type'], "sizes": {}} for item in r_defs.data}
                
                for var in r_vars.data:
                    prod_name = var['product_name']
                    if prod_name in temp_dict:
                        if temp_dict[prod_name]['type'] == 'gram':
                            # سعر الجرام هو سعر ثابت، نخزنه مباشرة
                            temp_dict[prod_name]['price_per_gram'] = float(var['price'])
                        else:
                            # للمنتجات بالوحدة (Unit)، نجمع الأحجام والأسعار
                            temp_dict[prod_name]['sizes'][var['variant_name']] = float(var['price'])

                self.products_dict = temp_dict
                self.product_names = sorted(self.products_dict.keys())
                
            except Exception as e:
                print(f"ERROR: Failed to load products in EditTab: {e}")

        threading.Thread(target=fetch_task, daemon=True).start()


    # ---------------------------------------------------------
    # دوال البحث وعرض الفاتورة
    # ---------------------------------------------------------
    def search_invoice(self):
        key = self.search_entry.get().strip()
        if not key: return
        
        self.status_label.configure(text="جاري البحث...", text_color="blue")
        self.frame.update_idletasks()
        
        try:
            query = self.supabase.table('invoices').select('*, invoice_items(*)')
            if key.isdigit():
                query = query.eq('invoice_id', int(key))
            else:
                query = query.ilike('customer_name', f'%{key}%').order('invoice_id', desc=True)
            
            # تم تعديل هذا الجزء للبحث عن أول نتيجة فقط
            res = query.limit(1).execute() 
            if not res.data: raise Exception("Not found")
            self.loaded_invoice = res.data[0]
            
            self._display_invoice()
            self.status_label.configure(text="✅ تم تحميل الفاتورة", text_color="green")
        except:
            self.loaded_invoice = None
            self.info_text.configure(state="normal"); self.info_text.delete("1.0", "end"); self.info_text.insert("1.0", "⚠️ لم يتم العثور على فاتورة مطابقة.", "right"); self.info_text.configure(state="disabled")
            self.status_label.configure(text="خطأ: لم يتم العثور على الفاتورة", text_color="orange")

    def _display_invoice(self):
        if not self.loaded_invoice: return
        inv = self.loaded_invoice
        items = inv.get('invoice_items', [])
        
        date_str = inv['invoice_date']
        try: date_str = date_str.split('T')[0] + " " + date_str.split('T')[1][:5]
        except: pass

        sep = "=" * 55
        thin_sep = "-" * 55

        txt = f"\n{sep}\n"
        txt += f"             🧾 فاتورة مبيعات #{inv['invoice_id']}             \n"
        txt += f"{sep}\n\n"
        
        # --- تعديل عرض معلومات العميل ---
        phone_1 = inv.get('customer_phone') or 'غير مسجل'
        phone_2 = inv.get('customer_alt_phone') or '' 
        
        phone_display = phone_1
        if phone_2:
            phone_display += f" / {phone_2}"

        txt += f"📅 التاريخ : {date_str}\n"
        txt += f"👤 العميل  : {inv['customer_name']}\n"
        txt += f"📞 الهاتف  : {phone_display}\n" 
        txt += f"📍 العنوان : {inv.get('customer_address') or 'غير مسجل'}\n"
        txt += f"حالة الطلب : {inv.get('status') or 'غير معروفة'}\n"
        # -------------------------------
        
        txt += f"\n{thin_sep}\n"
        txt += f" {'الصنف':<25} | {'التفاصيل':<15} | {'السعر'}\n"
        txt += f"{thin_sep}\n"
        
        for i in items:
            name = i['product_name'][:25]
            details = str(i['details'])
            price = f"{i['sub_total']} ج"
            txt += f" • {name:<23} | {details:<15} | {price}\n"
            
        txt += f"{thin_sep}\n\n"
        
        sub = float(inv['sub_total'] or 0)
        disc = float(inv['discount_amount'] or 0)
        ship = float(inv['shipping_cost'] or 0)
        final = float(inv['final_total'] or 0)
        refund = float(inv.get('refund_amount', 0) or 0)
        notes = inv.get('notes', '') or ''
        
        txt += f"💵 المجموع الفرعي :  {sub:10.2f} ج\n"
        if disc > 0:
            txt += f"🏷️ الخصم          : -{disc:10.2f} ج\n"
        if ship > 0:
            txt += f"🚚 الشحن          : +{ship:10.2f} ج\n"
            
        txt += f"\n{sep}\n"
        txt += f"💰 الإجمالي النهائي :  {final:10.2f} ج\n"
        
        if refund > 0:
            txt += f"⚠️ تم استرداد     : -{refund:10.2f} ج\n"
            txt += f"ℹ️ سبب الاسترداد  : {inv.get('refund_reason', '')}\n"
            net_total = final - refund
            txt += f"✅ الصافي بعد الرد :  {net_total:10.2f} ج\n"
        
        if notes:
            txt += f"\n📝 ملاحظات:\n{notes}\n"
            
        txt += f"{sep}\n"
        
        self.info_text.configure(state="normal")
        self.info_text.delete("1.0", "end")
        self.info_text.insert("1.0", txt)
        try: self.info_text._textbox.tag_add("right", "1.0", "end")
        except: pass
        self.info_text.configure(state="disabled")

    # ---------------------------------------------------------
    # 1. إضافة صنف
    # ---------------------------------------------------------
    def open_add_item_window(self):
        if not self.loaded_invoice: messagebox.showwarning("", "اختر فاتورة أولاً"); return
        if not self.product_names: messagebox.showwarning("", "جاري تحميل المنتجات. حاول مرة أخرى."); return
        
        win = ctk.CTkToplevel(self.frame)
        win.title("إضافة صنف")
        win.geometry("400x350")
        
        ctk.CTkLabel(win, text="المنتج:").pack(pady=5)
        cb_prod = ctk.CTkComboBox(win, values=self.product_names, width=300, state="readonly")
        cb_prod.pack(pady=5)
        
        cb_size = ctk.CTkComboBox(win, values=["اختر حجم..."], width=300, state="disabled")
        cb_size.pack(pady=5)
        
        # 👈 تحسين تحديث الأحجام
        def update_sizes(choice):
            prod = self.products_dict.get(choice)
            if not prod: 
                cb_size.configure(values=["اختر حجم..."], state="disabled")
                return
            
            if prod['type'] == 'unit':
                sizes = list(prod['sizes'].keys())
                if not sizes: 
                    cb_size.configure(values=["لا توجد أحجام"], state="disabled"); return
                
                cb_size.configure(values=sizes, state="readonly")
                cb_size.set(sizes[0])
            else: # gram
                # لمنتجات الجرام، نتأكد من وجود سعر الجرام
                if prod.get('price_per_gram') is None:
                    cb_size.configure(values=["لا يوجد سعر للجرام"], state="disabled")
                else:
                    cb_size.configure(values=[f"سعر الجرام: {prod['price_per_gram']} ج"], state="disabled")
        
        cb_prod.configure(command=update_sizes)
        if self.product_names: cb_prod.set(self.product_names[0]); update_sizes(self.product_names[0])
        
        ctk.CTkLabel(win, text="العدد / الكمية:").pack(pady=5)
        entry_qty = ctk.CTkEntry(win, placeholder_text="العدد أو الوزن بالجرام", justify="right")
        entry_qty.pack(pady=5)
        
        def save():
            name = cb_prod.get()
            prod = self.products_dict.get(name)

            if not prod: 
                messagebox.showerror("خطأ", "المنتج غير محدد أو غير موجود."); return
            
            try:
                qty = float(entry_qty.get())
                if qty <= 0: raise ValueError("الكمية يجب أن تكون موجبة.")
                
                if prod['type'] == 'unit':
                    size = cb_size.get()
                    if size in ["اختر حجم...", "لا توجد أحجام"]: 
                        messagebox.showerror("خطأ", "يجب اختيار حجم صحيح."); return
                        
                    price_per_unit = prod['sizes'].get(size)
                    if price_per_unit is None: raise KeyError("الحجم غير موجود.")

                    price = price_per_unit * qty
                    details = f"{int(qty)} × {size}"
                    
                else: # gram
                    if prod.get('price_per_gram') is None: 
                        messagebox.showerror("خطأ", "لم يتم تحديد سعر الجرام للمنتج."); return
                        
                    price = prod['price_per_gram'] * qty
                    details = f"{qty} جم"
                
                # خصم المخزون (qty بالسالب)
                self._update_stock(name, details, -qty) 
                
                self.supabase.table('invoice_items').insert({
                    "invoice_id": self.loaded_invoice['invoice_id'],
                    "product_name": name, "details": details, "sub_total": price
                }).execute()
                
                self._recalc_totals()
                win.destroy(); self.search_invoice()
                
            except ValueError as ve:
                messagebox.showerror("خطأ إدخال", f"تأكد من إدخال رقم صحيح للكمية: {ve}")
            except Exception as e:
                messagebox.showerror("خطأ", f"فشل إضافة الصنف: {e}")
                
        ctk.CTkButton(win, text="حفظ وإضافة", command=save, fg_color="green").pack(pady=20)

    # ---------------------------------------------------------
    # 2. حذف صنف
    # ---------------------------------------------------------
    def open_delete_item_window(self):
        if not self.loaded_invoice: return
        items = self.loaded_invoice.get('invoice_items', [])
        if not items: messagebox.showinfo("", "الفاتورة فارغة"); return
        
        win = ctk.CTkToplevel(self.frame)
        win.title("حذف صنف")
        win.geometry("450x200")
        
        # لضمان عدم وجود تكرار أو خطأ في عرض العناصر، نستخدم item_id في البداية
        items_str = [f"{i['item_id']} | {i['product_name']} | {i['details']} | {i['sub_total']} ج" for i in items]
        cb = ctk.CTkComboBox(win, values=items_str, width=400, state="readonly", justify="right")
        cb.pack(pady=20); cb.set(items_str[0])
        
        def delete():
            sel = cb.get()
            if not sel: return
            try:
                # استخراج ID من بداية السلسلة
                item_id = int(sel.split(' | ')[0])
                
                item_data = next(i for i in items if i['item_id'] == item_id)
                qty = self._extract_qty(item_data['details'])
                
                # استرجاع المخزون (qty بالموجب)
                self._update_stock(item_data['product_name'], item_data['details'], qty)
                
                self.supabase.table('invoice_items').delete().eq('item_id', item_id).execute()
                self._recalc_totals()
                win.destroy(); self.search_invoice()
            except Exception as e:
                messagebox.showerror("خطأ", f"فشل الحذف: {e}")
            
        ctk.CTkButton(win, text="تأكيد الحذف", command=delete, fg_color="red").pack()

    # ---------------------------------------------------------
    # 3. تعديل المالية
    # ---------------------------------------------------------
    def open_financials_window(self):
        if not self.loaded_invoice: return
        inv = self.loaded_invoice
        
        win = ctk.CTkToplevel(self.frame)
        win.title("تعديل الخصم والشحن")
        win.geometry("400x350")
        
        ctk.CTkLabel(win, text="الشحن (ج):").pack(); e_ship = ctk.CTkEntry(win); e_ship.insert(0, inv['shipping_cost']); e_ship.pack(pady=5)
        ctk.CTkLabel(win, text="قيمة الخصم:").pack(); e_disc = ctk.CTkEntry(win); e_disc.insert(0, inv['discount_amount']); e_disc.pack(pady=5)
        
        seg = ctk.CTkSegmentedButton(win, values=["مبلغ ثابت", "نسبة %"]); seg.pack(pady=5); seg.set("مبلغ ثابت")
        
        def save():
            try:
                ship = float(e_ship.get() or 0)
                raw = float(e_disc.get() or 0)
                
                # نحتاج إلى جلب المجموع الفرعي الأحدث قبل حساب النسبة
                inv_data = self.supabase.table('invoices').select('sub_total').eq('invoice_id', inv['invoice_id']).single().execute().data
                current_sub_total = float(inv_data['sub_total'])
                
                disc = (current_sub_total * raw / 100) if seg.get() == "نسبة %" else raw
                
                self.supabase.table('invoices').update({
                    'shipping_cost': ship, 'discount_amount': disc
                }).eq('invoice_id', inv['invoice_id']).execute()
                
                self._recalc_totals()
                win.destroy(); self.search_invoice()
            except: messagebox.showerror("خطأ", "أدخل أرقام صحيحة")
        
        ctk.CTkButton(win, text="حفظ", command=save, fg_color="#f9a825", text_color="black").pack(pady=20)

    # ---------------------------------------------------------
    # 4. تعديل العميل (تمت إضافة الهاتف الثاني)
    # ---------------------------------------------------------
    def open_customer_window(self):
        if not self.loaded_invoice: return
        inv = self.loaded_invoice
        win = ctk.CTkToplevel(self.frame)
        win.title("تعديل العميل")
        win.geometry("400x350")
        
        ctk.CTkLabel(win, text="الاسم:").pack(); e_n = ctk.CTkEntry(win); e_n.insert(0, inv['customer_name']); e_n.pack(pady=5)
        
        # === الهاتف الأول ===
        ctk.CTkLabel(win, text="الهاتف (1):").pack(); e_p = ctk.CTkEntry(win); e_p.insert(0, inv.get('customer_phone','') or ""); e_p.pack(pady=5)
        
        # === الهاتف الثاني (نستخدم customer_alt_phone لحفظ البيانات الجديدة) ===
        ctk.CTkLabel(win, text="الهاتف (2):").pack()
        # محاولة القراءة من alt_phone
        current_alt_phone = inv.get('customer_alt_phone') or ""
        e_p2 = ctk.CTkEntry(win)
        e_p2.insert(0, current_alt_phone) 
        e_p2.pack(pady=5)
        # ====================

        ctk.CTkLabel(win, text="العنوان الجديد:").pack(pady=5)
        addr_entry = ctk.CTkEntry(win, justify="right", width=300)
        addr_entry.insert(0, inv.get('customer_address', '') or "")
        addr_entry.pack(pady=5)
        
        def save():
            self.supabase.table('invoices').update({
                'customer_name': e_n.get(),
                'customer_phone': e_p.get(),
                'customer_alt_phone': e_p2.get(), # <=== حفظ الرقم الثاني بالاسم الصحيح
                'customer_address': addr_entry.get()
            }).eq('invoice_id', inv['invoice_id']).execute()
            win.destroy(); self.search_invoice()
            
        ctk.CTkButton(win, text="حفظ", command=save).pack(pady=20)

    # ---------------------------------------------------------
    # 5. تسجيل مرتجع / تالف (مطور وذكي)
    # ---------------------------------------------------------
    def open_refund_window(self):
        if not self.loaded_invoice: 
            messagebox.showwarning("", "اختر فاتورة أولاً")
            return
        
        inv = self.loaded_invoice
        win = ctk.CTkToplevel(self.frame)
        win.title("تسجيل مرتجع / تالف")
        win.geometry("500x550")
        
        # نحتاج إلى جلب الإجمالي النهائي الأحدث
        latest_inv_data = self.supabase.table('invoices').select('final_total, refund_amount, refund_reason').eq('invoice_id', inv['invoice_id']).single().execute().data
        
        curr_refund = latest_inv_data.get('refund_amount', 0) or 0
        curr_reason = latest_inv_data.get('refund_reason', '') or ''
        invoice_total = float(latest_inv_data.get('final_total', 0))
        
        ctk.CTkLabel(win, text=f"الإجمالي النهائي للفاتورة: {invoice_total} ج", font=ctk.CTkFont(size=16, weight="bold")).pack(pady=10)

        # --- اختيار نوع الاسترجاع ---
        type_var = ctk.StringVar(value="صنف محدد")
        
        def toggle_mode(value):
            if value == "الأوردر بالكامل":
                item_frame.pack_forget()
                entry_amount.delete(0, 'end')
                entry_amount.insert(0, str(invoice_total))
                entry_reason.delete(0, 'end')
                entry_reason.insert(0, "إلغاء الأوردر بالكامل / استرجاع كلي")
            else:
                item_frame.pack(after=type_seg, pady=10, fill="x", padx=20)
                entry_amount.delete(0, 'end')
                entry_amount.insert(0, str(curr_refund) if curr_refund else "0.0")
                entry_reason.delete(0, 'end')
                entry_reason.insert(0, curr_reason)

        type_seg = ctk.CTkSegmentedButton(win, values=["صنف محدد", "الأوردر بالكامل"], command=toggle_mode, variable=type_var)
        type_seg.pack(pady=5)

        # --- إطار اختيار الصنف ---
        item_frame = ctk.CTkFrame(win, fg_color="transparent")
        item_frame.pack(pady=10, fill="x", padx=20)
        
        ctk.CTkLabel(item_frame, text="اختر الصنف التالف:").pack(anchor="e")
        product_combo = ctk.CTkComboBox(item_frame, values=self.product_names, width=300, justify="right", state="readonly")
        product_combo.pack(pady=(0, 5))
        
        details_frame = ctk.CTkFrame(item_frame, fg_color="transparent")
        details_frame.pack(fill="x", pady=5)
        
        size_combo = ctk.CTkComboBox(details_frame, values=[], width=200, justify="right", state="disabled")
        weight_entry = ctk.CTkEntry(details_frame, placeholder_text="الوزن بالجرام", justify="right", width=200)
        
        def on_product_change(choice):
            product = self.products_dict.get(choice)
            if not product: return
            size_combo.pack_forget(); weight_entry.pack_forget()
            if product['type'] == 'unit':
                sizes = list(product['sizes'].keys())
                size_combo.configure(values=sizes, state="readonly")
                size_combo.set(sizes[0])
                size_combo.pack(pady=2)
            elif product['type'] == 'gram':
                weight_entry.delete(0, 'end')
                weight_entry.pack(pady=2)

        product_combo.configure(command=on_product_change)
        product_combo.set(self.product_names[0] if self.product_names else "اختر الصنف...") # تحديد قيمة أولية

        ctk.CTkLabel(item_frame, text="العدد التالف:").pack(anchor="e")
        qty_entry = ctk.CTkEntry(item_frame, placeholder_text="1", justify="right", width=100)
        qty_entry.insert(0, "1")
        qty_entry.pack(pady=(0, 10))

        def calculate_price():
            if type_var.get() == "الأوردر بالكامل": return
            prod_name = product_combo.get()
            product = self.products_dict.get(prod_name)
            if not product: messagebox.showerror("خطأ", "اختر صنفاً أولاً"); return
                
            try:
                qty = float(qty_entry.get())
                price = 0.0
                if product['type'] == 'unit':
                    size = size_combo.get()
                    price_per_unit = product['sizes'].get(size, 0)
                    price = price_per_unit * qty
                    reason_text = f"تالف: {prod_name} ({size}) - عدد {int(qty)}"
                elif product['type'] == 'gram':
                    weight = float(weight_entry.get())
                    price_per_gram = product.get('price_per_gram', 0)
                    price = (weight * price_per_gram) * qty
                    reason_text = f"تالف: {prod_name} ({weight} جم)"

                entry_amount.delete(0, 'end')
                entry_amount.insert(0, str(price))
                current_r = entry_reason.get()
                if not current_r: entry_reason.insert(0, reason_text)
                else: entry_reason.delete(0, 'end'); entry_reason.insert(0, current_r + " + " + reason_text)

            except ValueError:
                messagebox.showerror("خطأ", "تأكد من إدخال الأرقام بشكل صحيح")

        ctk.CTkButton(item_frame, text="⬇️ احسب القيمة وأضفها ⬇️", command=calculate_price, fg_color="#555").pack(fill="x")

        ctk.CTkLabel(win, text="قيمة المبلغ المسترد (المرتجع):", font=ctk.CTkFont(weight="bold")).pack(pady=(10, 5))
        entry_amount = ctk.CTkEntry(win, justify='right', placeholder_text="0.0", font=ctk.CTkFont(size=16, weight="bold"))
        entry_amount.insert(0, f"{curr_refund:.2f}")
        entry_amount.pack(pady=5)
        
        ctk.CTkLabel(win, text="سبب الاسترجاع / ملاحظات:").pack(pady=(10, 5))
        entry_reason = ctk.CTkEntry(win, justify='right', width=350, placeholder_text="سيتم ملؤه تلقائياً أو اكتب يدوياً...")
        entry_reason.insert(0, curr_reason)
        entry_reason.pack(pady=5)
        
        def save_refund():
            try:
                amount_str = entry_amount.get()
                amount = float(amount_str) if amount_str else 0.0
                reason = entry_reason.get().strip()
                if amount > invoice_total:
                    if not messagebox.askyesno("تنبيه", f"قيمة المرتجع ({amount:,.2f} ج) أكبر من إجمالي الفاتورة ({invoice_total:,.2f} ج)! هل أنت متأكد؟"): return
                
                # تحديث الفاتورة بالبيانات الجديدة
                self.supabase.table('invoices').update({'refund_amount': amount, 'refund_reason': reason}).eq('invoice_id', inv['invoice_id']).execute()
                
                # تحديث سجلات المخزون إذا كان الاسترجاع كلياً (إلغاء الفاتورة)
                if type_var.get() == "الأوردر بالكامل":
                    # 👈 استدعاء دالة الإلغاء بدلاً من الحذف
                    self.delete_entire_invoice(skip_prompt=True, delete_permanently=False) 
                    messagebox.showinfo("نجاح", "تم إلغاء الأوردر بالكامل واسترجاع المخزون وتحديث الحالة إلى 'ملغي'.")
                else:
                    messagebox.showinfo("نجاح", "تم تسجيل بيانات المرتجع بنجاح.")
                    
                win.destroy(); self.search_invoice()
                
            except ValueError: messagebox.showerror("خطأ", "الرجاء إدخال قيمة رقمية صحيحة للمبلغ.")
            except Exception as e: messagebox.showerror("خطأ", f"حدث خطأ أثناء الحفظ: {e}")
                
        ctk.CTkButton(win, text="💾 حفظ التسوية النهائية", command=save_refund, fg_color="#ad1457", height=40, font=ctk.CTkFont(weight="bold")).pack(pady=20, fill="x", padx=20)
        
        # التأكد من الحالة الأولية للواجهة
        toggle_mode(type_var.get()) 


    # ---------------------------------------------------------
    # 6. تعديل ملاحظات الفاتورة
    # ---------------------------------------------------------
    def open_notes_window(self):
        """نافذة لتعديل ملاحظات الفاتورة"""
        if not self.loaded_invoice: 
            messagebox.showwarning("", "اختر فاتورة أولاً")
            return
        
        inv = self.loaded_invoice
        win = ctk.CTkToplevel(self.frame)
        win.title("ملاحظات الفاتورة")
        win.geometry("400x300")
        
        ctk.CTkLabel(win, text="ملاحظات تظهر في الطباعة:").pack(pady=10)
        
        text_notes = ctk.CTkTextbox(win, width=350, height=150, font=ctk.CTkFont(family="Cairo", size=14))
        text_notes.pack(pady=5)
        
        current_notes = inv.get('notes') or ""
        text_notes.insert("1.0", current_notes)
        
        try: 
            text_notes._textbox.tag_config("right", justify='right')
            text_notes._textbox.tag_add("right", "1.0", "end")
        except: pass

        def save_notes():
            new_notes = text_notes.get("1.0", "end-1c").strip()
            try:
                self.supabase.table('invoices').update({
                    'notes': new_notes
                }).eq('invoice_id', inv['invoice_id']).execute()
                
                messagebox.showinfo("نجاح", "تم حفظ الملاحظات.")
                win.destroy()
                self.search_invoice()
            except Exception as e:
                messagebox.showerror("خطأ", f"فشل الحفظ: {e}")
                
        ctk.CTkButton(win, text="حفظ الملاحظات", command=save_notes, fg_color="green").pack(pady=20)

    # ---------------------------------------------------------
    # 7. إلغاء/حذف الفاتورة بالكامل (تم تعديل المنطق للحفاظ على السجل)
    # ---------------------------------------------------------
    def delete_entire_invoice(self, skip_prompt=False, delete_permanently=False):
        """
        تقوم بإلغاء الفاتورة (تغيير الحالة لـ 'ملغي') واسترجاع المخزون، 
        أو حذفها نهائياً إذا كانت delete_permanently = True.
        """
        if not self.loaded_invoice: return
        
        # التحذير عند الإلغاء
        if not skip_prompt and not delete_permanently:
            if not messagebox.askyesno("تأكيد الإلغاء", "سيتم إلغاء الفاتورة نهائياً واسترجاع جميع الكميات للمخزون، وتغيير حالتها إلى 'ملغي'. هل أنت متأكد؟"): return
            
        try:
            # 1. استرجاع المخزون لجميع الأصناف
            for item in self.loaded_invoice.get('invoice_items', []):
                qty = self._extract_qty(item['details'])
                self._update_stock(item['product_name'], item['details'], qty)
            
            if delete_permanently:
                # 2. الحذف النهائي (للزوال التام من قاعدة البيانات)
                self.supabase.table('invoices').delete().eq('invoice_id', self.loaded_invoice['invoice_id']).execute()
                msg = "✅ تم حذف الفاتورة نهائياً واسترجاع المخزون."
            else:
                # 2. الإلغاء وتغيير الحالة (للحفاظ على السجل)
                self.supabase.table('invoices').update({'status': 'ملغي', 'refund_amount': 0.0, 'refund_reason': 'إلغاء كلي مع استرجاع المخزون'}).eq('invoice_id', self.loaded_invoice['invoice_id']).execute()
                msg = "✅ تم إلغاء الفاتورة واسترجاع المخزون بنجاح."

            self.loaded_invoice = None
            if not skip_prompt:
                self.search_entry.delete(0, 'end')
                self.info_text.configure(state="normal"); self.info_text.delete("1.0", "end"); self.info_text.insert("1.0", msg, "right"); self.info_text.configure(state="disabled")
            
        except Exception as e: 
            messagebox.showerror("خطأ", f"فشل إلغاء/حذف الفاتورة: {e}")
            self.search_invoice()


    # ---------------------------------------------------------
    # Helpers
    # ---------------------------------------------------------
    def _recalc_totals(self):
        inv_id = self.loaded_invoice['invoice_id']
        # جلب أحدث بيانات الأصناف
        items = self.supabase.table('invoice_items').select('sub_total').eq('invoice_id', inv_id).execute().data
        new_sub = sum([float(i['sub_total']) for i in items])
        
        # جلب بيانات الخصم والشحن والرد
        inv_data = self.supabase.table('invoices').select('discount_amount, shipping_cost').eq('invoice_id', inv_id).single().execute().data
        
        final = new_sub - float(inv_data['discount_amount']) + float(inv_data['shipping_cost'])
        
        # تحديث المجموع الفرعي والإجمالي النهائي في قاعدة البيانات
        self.supabase.table('invoices').update({'sub_total': new_sub, 'final_total': final}).eq('invoice_id', inv_id).execute()
        
        # تحديث الكائن المحمل محلياً (ضروري لتحديث العرض لاحقاً)
        self.loaded_invoice['sub_total'] = new_sub
        self.loaded_invoice['final_total'] = final


    def _update_stock(self, name, details, qty_change):
        sku = name
        # يتم استخدام split('×')[-1].strip() لاستخلاص الحجم (مثلاً '450جم')
        if "×" in details: 
            size = details.split('×')[-1].strip()
            # التأكد من إزالة أي وحدات قبل البحث عن SKU
            sku = f"{name} - {size.replace('جم', '').replace('مل', '').strip()}" 
        
        try:
            res = self.supabase.table('inventory').select('stock_level').eq('item_sku', sku).execute()
            if res.data:
                curr = res.data[0]['stock_level']
                self.supabase.table('inventory').update({'stock_level': curr + qty_change}).eq('item_sku', sku).execute()
        except: 
            pass


    def _extract_qty(self, details):
        """يستخرج الكمية/الوزن من حقل التفاصيل"""
        try:
            # حالة الوحدة (مثال: 2 × 920جم)
            if "×" in details: 
                # نحتاج فقط لقراءة العدد (الرقم قبل رمز '×')
                return float(re.split(r'\s*[×x]\s*', details)[0].strip())
            
            # حالة الجرام (مثال: 50 جم)
            match = re.search(r'(\d+(\.\d+)?)', details)
            if match:
                return float(match.group(1))
            
            return 0
        except: 
            return 0