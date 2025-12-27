import customtkinter as ctk
import tkinter as tk
from tkinter import ttk, messagebox
from datetime import datetime
import threading
import requests
import re
import os
import sys
import pathlib
from supabase import Client
import time 

# التحقق من مكتبة الطباعة
try:
    from weasyprint import HTML
    PDF_AVAILABLE = True
except ImportError:
    PDF_AVAILABLE = False

# ========== قائمة المنتجات (تم حذف القائمة الثابتة PRODUCTS_LIST) ==========
# سيتم تحميل المنتجات من Supabase

class ProductEditorWindow(ctk.CTkToplevel):
    def __init__(self, parent, supabase_client: Client, refresh_callback):
        super().__init__(parent)
        self.title("إدارة المنتجات والأسعار")
        self.geometry("800x650")
        self.transient(parent)
        self.grab_set()
        
        self.supabase = supabase_client
        self.refresh_callback = refresh_callback
        self.current_products = {} 

        self.create_editor_widgets()
        self.load_products()

    def create_editor_widgets(self):
        main_frame = ctk.CTkFrame(self)
        main_frame.pack(fill="both", expand=True, padx=10, pady=10)
        main_frame.grid_columnconfigure(0, weight=1)
        main_frame.grid_columnconfigure(1, weight=1)
        main_frame.grid_rowconfigure(0, weight=1)
        
        # --- قسم عرض المنتجات (اليسار) ---
        list_frame = ctk.CTkFrame(main_frame, border_width=2)
        list_frame.grid(row=0, column=0, sticky="nsew", padx=(0, 5), pady=5)
        ctk.CTkLabel(list_frame, text="قائمة المنتجات الرئيسية", font=ctk.CTkFont(weight="bold")).pack(pady=5)
        
        self.product_listbox = tk.Listbox(list_frame, height=15, selectmode=tk.SINGLE, font=('Arial', 12), justify='right')
        self.product_listbox.pack(fill="both", expand=True, padx=10, pady=5)
        self.product_listbox.bind("<<ListboxSelect>>", self.on_product_select)
        
        add_btn = ctk.CTkButton(list_frame, text="➕ إضافة منتج رئيسي جديد", command=self.open_add_product_dialog)
        add_btn.pack(pady=10, padx=10, fill="x")

        # --- قسم تفاصيل وأحجام المنتج (اليمين) ---
        detail_frame = ctk.CTkFrame(main_frame, border_width=2)
        detail_frame.grid(row=0, column=1, sticky="nsew", padx=(5, 0), pady=5)
        ctk.CTkLabel(detail_frame, text="تفاصيل الحجم/الجرام والأسعار", font=ctk.CTkFont(weight="bold")).pack(pady=5)
        
        self.variant_tree = ttk.Treeview(detail_frame, columns=("v","p"), show="headings", height=10)
        self.variant_tree.heading("v", text="الاسم/الحجم"); self.variant_tree.heading("p", text="السعر")
        self.variant_tree.column("v", width=150, anchor=tk.E); self.variant_tree.column("p", width=80, anchor=tk.E)
        self.variant_tree.pack(fill="x", padx=10, pady=5)

        # أزرار الإدارة
        btn_frame = ctk.CTkFrame(detail_frame, fg_color="transparent")
        btn_frame.pack(fill="x", padx=10, pady=5)
        ctk.CTkButton(btn_frame, text="➕ إضافة حجم/سعر", command=self.open_add_variant_dialog).pack(side="right", padx=5)
        ctk.CTkButton(btn_frame, text="✏️ تعديل محدد", command=self.open_edit_variant_dialog, fg_color="#1f6aa5").pack(side="right", padx=5)
        ctk.CTkButton(btn_frame, text="❌ حذف محدد", command=self.delete_variant, fg_color="#c0392b").pack(side="right")
        
        ctk.CTkButton(detail_frame, text="❌ حذف المنتج الرئيسي بالكامل", command=self.delete_product, fg_color="red").pack(fill="x", padx=10, pady=(10, 0))

        # زر الإغلاق والتحديث
        ctk.CTkButton(self, text="إغلاق وحفظ", command=self.close_window).pack(pady=10)


    def load_products(self):
        """تحميل المنتجات الرئيسية وأنواعها من قاعدة البيانات"""
        try:
            r_def = self.supabase.table('product_definitions').select('name, type').eq('is_active', True).execute()
            r_var = self.supabase.table('product_variants').select('product_name, variant_name, price').execute()
            
            self.current_products = {}
            for p in r_def.data:
                self.current_products[p['name']] = {'type': p['type'], 'variants': []}

            for v in r_var.data:
                if v['product_name'] in self.current_products:
                    self.current_products[v['product_name']]['variants'].append({
                        'variant_name': v['variant_name'],
                        'price': float(v['price'])
                    })

            self.product_listbox.delete(0, tk.END)
            for name in self.current_products.keys():
                self.product_listbox.insert(tk.END, name)

            self.update_invoice_products()

        except Exception as e:
            messagebox.showerror("خطأ تحميل", f"فشل تحميل بيانات المنتجات: {e}")

    def on_product_select(self, event):
        """عرض تفاصيل المنتج المختار في Treeview"""
        selected_index = self.product_listbox.curselection()
        if not selected_index: return
        
        product_name = self.product_listbox.get(selected_index[0])
        product_data = self.current_products.get(product_name)
        
        self.variant_tree.delete(*self.variant_tree.get_children())
        if product_data and product_data['variants']:
            for v in product_data['variants']:
                self.variant_tree.insert("", "end", iid=v['variant_name'], 
                                         values=(v['variant_name'], f"{v['price']:.2f} ج"))

    def open_add_product_dialog(self):
        """إضافة منتج رئيسي جديد"""
        dialog = ctk.CTkInputDialog(text="اسم المنتج:", title="إضافة منتج رئيسي")
        name = dialog.get_input()
        if name:
            type_dialog = ctk.CTkInputDialog(text="نوع المنتج (unit أو gram):", title="نوع المنتج")
            prod_type = type_dialog.get_input()
            if prod_type in ['unit', 'gram']:
                try:
                    self.supabase.table('product_definitions').insert({'name': name, 'type': prod_type}).execute()
                    self.load_products()
                    messagebox.showinfo("نجاح", "تم إضافة المنتج بنجاح.")
                except Exception as e:
                    messagebox.showerror("خطأ", f"فشل إضافة المنتج: {e}")
            else:
                messagebox.showwarning("تحذير", "النوع يجب أن يكون 'unit' أو 'gram'.")

    def open_add_variant_dialog(self):
        """إضافة حجم/سعر لمنتج محدد"""
        selected_index = self.product_listbox.curselection()
        if not selected_index: 
            messagebox.showwarning("تحذير", "يجب اختيار منتج رئيسي أولاً.")
            return

        product_name = self.product_listbox.get(selected_index[0])
        
        v_name = ctk.CTkInputDialog(text="اسم الحجم (مثال: 920جم) أو 'سعر الجرام':", title=f"إضافة حجم لـ {product_name}").get_input()
        if not v_name: return
        
        v_price_str = ctk.CTkInputDialog(text="السعر:", title=f"سعر {v_name}").get_input()
        try:
            v_price = float(v_price_str)
            self.supabase.table('product_variants').insert({
                'product_name': product_name, 
                'variant_name': v_name, 
                'price': v_price
            }).execute()
            self.load_products()
            self.on_product_select(None)
            messagebox.showinfo("نجاح", "تم إضافة الحجم/السعر بنجاح.")
        except ValueError:
            messagebox.showerror("خطأ", "يجب إدخال سعر رقمي صحيح.")
        except Exception as e:
            messagebox.showerror("خطأ", f"فشل إضافة الحجم: {e}")

    def open_edit_variant_dialog(self):
        """تعديل سعر حجم/سعر محدد - تم حل مشكلة AttributeError باستخدام Entry الداخلي"""
        selected_item = self.variant_tree.focus()
        if not selected_item:
            messagebox.showwarning("تحذير", "يجب اختيار حجم/سعر من القائمة أولاً.")
            return

        variant_name = self.variant_tree.item(selected_item, 'text') or self.variant_tree.item(selected_item, 'values')[0]
        selected_product_name = self.product_listbox.get(self.product_listbox.curselection()[0])
        
        current_price = self.variant_tree.item(selected_item, 'values')[1].replace(" ج", "")
        
        # === التصحيح لحل مشكلة set_text غير المدعومة ===
        dialog = ctk.CTkInputDialog(text=f"السعر الجديد لـ {variant_name}:", 
                                    title=f"تعديل سعر {selected_product_name}")
        
        # استخدام الـ Entry الداخلي لضبط القيمة الافتراضية إذا كان متاحًا
        if hasattr(dialog, "entry"):
            dialog.entry.delete(0, 'end')
            dialog.entry.insert(0, current_price)
            
        new_price_str = dialog.get_input()
        # ===============================================

        if not new_price_str: return
        
        try:
            new_price = float(new_price_str)
            self.supabase.table('product_variants').update({'price': new_price}).eq('product_name', selected_product_name).eq('variant_name', variant_name).execute()
            self.load_products()
            self.on_product_select(None)
            messagebox.showinfo("نجاح", "تم تعديل السعر بنجاح.")
        except ValueError:
            messagebox.showerror("خطأ", "يجب إدخال سعر رقمي صحيح.")
        except Exception as e:
            messagebox.showerror("خطأ", f"فشل تعديل السعر: {e}")

    def delete_variant(self):
        """حذف حجم/سعر محدد"""
        selected_item = self.variant_tree.focus()
        if not selected_item:
            messagebox.showwarning("تحذير", "يجب اختيار حجم/سعر من القائمة أولاً.")
            return

        variant_name = self.variant_tree.item(selected_item, 'text') or self.variant_tree.item(selected_item, 'values')[0]
        selected_product_name = self.product_listbox.get(self.product_listbox.curselection()[0])

        if messagebox.askyesno("تأكيد الحذف", f"هل أنت متأكد من حذف الحجم/السعر '{variant_name}' من المنتج '{selected_product_name}'؟"):
            try:
                self.supabase.table('product_variants').delete().eq('product_name', selected_product_name).eq('variant_name', variant_name).execute()
                self.load_products()
                self.on_product_select(None)
                messagebox.showinfo("نجاح", "تم حذف الحجم/السعر بنجاح.")
            except Exception as e:
                messagebox.showerror("خطأ", f"فشل حذف الحجم/السعر: {e}")

    def delete_product(self):
        """حذف المنتج الرئيسي بالكامل (جعله غير نشط)"""
        selected_index = self.product_listbox.curselection()
        if not selected_index: 
            messagebox.showwarning("تحذير", "يجب اختيار منتج رئيسي أولاً.")
            return
        
        product_name = self.product_listbox.get(selected_index[0])
        
        if messagebox.askyesno("تأكيد الحذف الكلي", f"هل أنت متأكد من حذف المنتج الرئيسي '{product_name}'؟ سيتم إخفاؤه من قائمة المنتجات."):
            try:
                self.supabase.table('product_definitions').update({'is_active': False}).eq('name', product_name).execute()
                self.load_products()
                messagebox.showinfo("نجاح", f"تم إخفاء المنتج '{product_name}' بنجاح.")
            except Exception as e:
                messagebox.showerror("خطأ", f"فشل حذف المنتج: {e}")

    def update_invoice_products(self):
        """تحديث قوائم المنتجات في واجهة الفاتورة الرئيسية"""
        product_names = sorted(self.current_products.keys())
        
        new_products_dict = {}
        for name, data in self.current_products.items():
            if data['type'] == 'gram':
                gram_variant = next((v for v in data['variants'] if v['variant_name'] == 'سعر الجرام'), None)
                if gram_variant:
                    new_products_dict[name] = {
                        "name": name, 
                        "type": "gram", 
                        "price_per_gram": gram_variant['price']
                    }
            elif data['type'] == 'unit':
                sizes = {v['variant_name']: v['price'] for v in data['variants']}
                new_products_dict[name] = {
                    "name": name, 
                    "type": "unit", 
                    "sizes": sizes
                }

        self.refresh_callback(new_products_dict, product_names)
        
    def close_window(self):
        self.update_invoice_products()
        self.destroy()

class InvoiceTab:
    def __init__(self, parent, supabase_client: Client, user_role: str):
        self.parent = parent
        self.supabase = supabase_client
        self.user_role = user_role
        
        self.TELEGRAM_BOT_TOKEN = "8106133230:AAHNkZ85E5iaIuFwtSJoOlFwf6IKk6t_Ctk"
        self.TELEGRAM_CHAT_ID = "-5094019377"
        
        self.current_order_items = []
        self.current_total_price = 0.0
        self.current_shipping_cost = 0.0
        self.customer_list = []
        self.selected_customer = None 
        
        self.PRODUCTS_DICT = {}
        self.PRODUCT_NAMES = []
        
        self.shipping_rates = {}

        self.create_widgets()
        self.refresh_customers_dropdown() 
        self.load_shipping_rates()
        self.load_products()
        
        self.update_invoice_id_label()
        self.start_id_auto_refresh()

    def create_widgets(self):
        self.main_frame = ctk.CTkFrame(self.parent)
        self.main_frame.pack(fill="both", expand=True, padx=10, pady=10)
        
        self.main_frame.grid_columnconfigure(0, weight=1)
        self.main_frame.grid_columnconfigure(1, weight=2)
        self.main_frame.grid_rowconfigure(1, weight=1)
        
        self.create_customer_section()
        self.create_products_section(self.main_frame)
        self.create_actions_section()

    def create_customer_section(self):
        left_column_frame = ctk.CTkFrame(self.main_frame, fg_color="transparent")
        left_column_frame.grid(row=0, column=0, rowspan=2, padx=(0, 10), pady=10, sticky="nsew")
        left_column_frame.grid_rowconfigure(1, weight=1)

        customer_frame = ctk.CTkFrame(left_column_frame)
        customer_frame.pack(fill="x", expand=False, pady=(0, 10))
        customer_frame.grid_columnconfigure(0, weight=1)
        
        ctk.CTkLabel(customer_frame, text="👤 بيانات العميل", font=ctk.CTkFont(size=18, weight="bold"), text_color="#2c3e50").grid(row=0, column=0, padx=15, pady=(15, 10), sticky="w")
        
        search_frame = ctk.CTkFrame(customer_frame, fg_color="transparent")
        search_frame.grid(row=1, column=0, padx=15, pady=5, sticky="ew")
        search_frame.grid_columnconfigure(0, weight=1)
        self.customer_search_entry = ctk.CTkEntry(search_frame, placeholder_text="بحث...", height=35, justify='right')
        self.customer_search_entry.grid(row=0, column=0, sticky="ew", padx=(0, 5))
        self.customer_search_entry.bind("<KeyRelease>", self.on_customer_search)
        ctk.CTkButton(search_frame, text="🔄", width=40, height=35, command=self.refresh_customers_dropdown).grid(row=0, column=1)
        
        self.customer_combobox = ctk.CTkComboBox(customer_frame, values=["عميل جديد..."], command=self.on_invoice_customer_select, state="readonly", height=35, justify='right')
        self.customer_combobox.grid(row=2, column=0, padx=15, pady=5, sticky="ew")
        self.customer_combobox.set("عميل جديد...")
        
        form_frame = ctk.CTkFrame(customer_frame, fg_color="transparent")
        form_frame.grid(row=3, column=0, padx=15, pady=10, sticky="ew")
        form_frame.grid_columnconfigure(0, weight=1)
        
        self.customer_name_entry = ctk.CTkEntry(form_frame, placeholder_text="اسم العميل *", height=35, justify='right')
        self.customer_name_entry.pack(pady=5, fill="x")
        
        self.customer_phone_entry = ctk.CTkEntry(form_frame, placeholder_text="رقم الهاتف (1)", height=35, justify='right')
        self.customer_phone_entry.pack(pady=5, fill="x")
        
        # === الإضافة: الرقم الثاني ===
        self.customer_phone_2_entry = ctk.CTkEntry(form_frame, placeholder_text="رقم الهاتف (2) اختياري", height=35, justify='right')
        self.customer_phone_2_entry.pack(pady=5, fill="x")
        # ===========================
        
        self.customer_address_entry = ctk.CTkEntry(form_frame, placeholder_text="العنوان", height=35, justify='right')
        self.customer_address_entry.pack(pady=5, fill="x")
        self.customer_notes_entry = ctk.CTkEntry(form_frame, placeholder_text="ملاحظات (اختياري)", height=35, justify='right')
        self.customer_notes_entry.pack(pady=5, fill="x")

        shipping_frame = ctk.CTkFrame(left_column_frame)
        shipping_frame.pack(fill="x", expand=False)
        shipping_frame.grid_columnconfigure(1, weight=1)

        header_frame = ctk.CTkFrame(shipping_frame, fg_color="transparent")
        header_frame.grid(row=0, column=0, columnspan=2, padx=10, pady=5, sticky="ew")
        ctk.CTkLabel(header_frame, text="🚚 الشحن:", font=ctk.CTkFont(weight="bold")).pack(side="right", padx=5)
        ctk.CTkButton(header_frame, text="✏️ تعديل أسعار الشحن", command=self.open_shipping_editor, height=25).pack(side="left", padx=5)
        
        self.shipping_region_combo = ctk.CTkComboBox(
            shipping_frame,
            values=["اختر المنطقة..."],
            state="readonly",
            justify='right',
            command=self.on_shipping_region_select
        )
        self.shipping_region_combo.grid(row=1, column=0, columnspan=2, padx=10, pady=5, sticky="ew")
        self.shipping_region_combo.set("اختر المنطقة...")
        
        ctk.CTkLabel(shipping_frame, text="تكلفة الشحن:", font=ctk.CTkFont(size=12)).grid(row=2, column=0, padx=10, pady=(5,10), sticky="w")
        self.shipping_cost_label = ctk.CTkLabel(shipping_frame, text="0.00 ج", text_color="#c0392b", font=ctk.CTkFont(weight="bold", size=16))
        self.shipping_cost_label.grid(row=2, column=1, sticky="e", padx=10, pady=(5,10))

    def create_products_section(self, parent):
        prod_frame = ctk.CTkFrame(parent)
        prod_frame.grid(row=0, column=1, rowspan=2, padx=(10, 0), pady=10, sticky="nsew")
        prod_frame.grid_columnconfigure(0, weight=1)
        prod_frame.grid_rowconfigure(2, weight=1)
        
        h_frame = ctk.CTkFrame(prod_frame, fg_color="transparent")
        h_frame.grid(row=0, column=0, padx=15, pady=10, sticky="ew")
        ctk.CTkLabel(h_frame, text="🛒 المنتجات", font=ctk.CTkFont(size=18, weight="bold")).pack(side="right")
        
        ctk.CTkButton(h_frame, text="✏️ تعديل المنتجات", command=self.open_product_editor, height=30, fg_color="#34495e").pack(side="left", padx=10)

        id_frame = ctk.CTkFrame(h_frame, fg_color="transparent")
        id_frame.pack(side="right")
        ctk.CTkButton(id_frame, text="🔄", width=30, height=20, command=self.update_invoice_id_label, fg_color="transparent", text_color="gray").pack(side="right", padx=5)
        self.next_invoice_id_label = ctk.CTkLabel(id_frame, text="#...", text_color="orange")
        self.next_invoice_id_label.pack(side="right")
        
        self.create_product_selection(prod_frame)
        self.create_cart_tree(prod_frame)
        self.create_totals_section(prod_frame)

    def open_product_editor(self):
        """فتح نافذة محرر المنتجات"""
        ProductEditorWindow(self.parent, self.supabase, self._update_product_data)
        
    def load_products(self):
        """تحميل المنتجات من قاعدة البيانات واستدعاء دالة التحديث"""
        try:
            r_def = self.supabase.table('product_definitions').select('name, type').eq('is_active', True).execute()
            r_var = self.supabase.table('product_variants').select('product_name, variant_name, price').execute()
            
            products_data = {}
            for p in r_def.data:
                products_data[p['name']] = {'type': p['type'], 'variants': []}

            for v in r_var.data:
                if v['product_name'] in products_data:
                    products_data[v['product_name']]['variants'].append({
                        'variant_name': v['variant_name'],
                        'price': float(v['price'])
                    })

            new_products_dict = {}
            product_names = []
            
            for name, data in products_data.items():
                product_names.append(name)
                if data['type'] == 'gram':
                    gram_variant = next((v for v in data['variants'] if v['variant_name'] == 'سعر الجرام'), None)
                    if gram_variant:
                        new_products_dict[name] = {
                            "name": name, 
                            "type": "gram", 
                            "price_per_gram": gram_variant['price']
                        }
                elif data['type'] == 'unit':
                    sizes = {v['variant_name']: v['price'] for v in data['variants']}
                    new_products_dict[name] = {
                        "name": name, 
                        "type": "unit", 
                        "sizes": sizes
                    }
            
            self._update_product_data(new_products_dict, sorted(product_names))

        except Exception as e:
            print(f"Error loading products from DB: {e}")
            messagebox.showerror("خطأ تحميل", "فشل تحميل قائمة المنتجات من قاعدة البيانات.")

    def _update_product_data(self, products_dict, product_names):
        """دالة مساعدة لتحديث المتغيرات وقائمة المنسدلة للمنتجات"""
        self.PRODUCTS_DICT = products_dict
        self.PRODUCT_NAMES = product_names
        
        if hasattr(self, 'product_combobox'):
            self.product_combobox.configure(values=self.PRODUCT_NAMES)
            self.product_combobox.set("اختر منتج...")

    def create_product_selection(self, parent):
        sel_frame = ctk.CTkFrame(parent)
        sel_frame.grid(row=1, column=0, padx=15, pady=5, sticky="ew")
        sel_frame.grid_columnconfigure(1, weight=1)
        
        ctk.CTkLabel(sel_frame, text="المنتج:").grid(row=0, column=0, padx=5)
        self.product_combobox = ctk.CTkComboBox(sel_frame, values=self.PRODUCT_NAMES, command=self.on_product_select, state="readonly", justify='right')
        self.product_combobox.grid(row=0, column=1, padx=5, pady=10, sticky="ew")
        self.product_combobox.set("اختر منتج...")
        
        self.qty_frame = ctk.CTkFrame(sel_frame, fg_color="transparent")
        self.qty_frame.grid(row=1, column=0, columnspan=2, sticky="ew")
        
        ctk.CTkButton(sel_frame, text="➕ إضافة", command=self.add_item, width=80).grid(row=0, column=2, rowspan=2, padx=10)

    def on_product_select(self, choice):
        for w in self.qty_frame.winfo_children(): w.destroy()
        prod = self.PRODUCTS_DICT.get(choice)
        if not prod: return
        
        if prod['type'] == 'gram':
            ctk.CTkLabel(self.qty_frame, text="الوزن (جم):").pack(side="left", padx=5)
            self.gram_entry = ctk.CTkEntry(self.qty_frame, width=80, justify='center'); self.gram_entry.pack(side="left")
            ctk.CTkLabel(self.qty_frame, text=f"{prod['price_per_gram']}ج/جم", text_color="green").pack(side="left", padx=5)
        else:
            ctk.CTkLabel(self.qty_frame, text="الحجم:").pack(side="left", padx=5)
            self.size_combo = ctk.CTkComboBox(self.qty_frame, values=list(prod['sizes'].keys()), width=100, state="readonly"); self.size_combo.pack(side="left")
            if prod['sizes']: self.size_combo.set(list(prod['sizes'].keys())[0])
            ctk.CTkLabel(self.qty_frame, text="العدد:").pack(side="left", padx=5)
            self.unit_entry = ctk.CTkEntry(self.qty_frame, width=60, justify='center'); self.unit_entry.pack(side="left")

    def add_item(self):
        name = self.product_combobox.get()
        prod = self.PRODUCTS_DICT.get(name)
        if not prod: return
        try:
            if prod['type'] == 'gram':
                qty = int(self.gram_entry.get())
                price = qty * prod['price_per_gram']
                details = f"{qty} جم"
            else:
                qty = int(self.unit_entry.get())
                sz = self.size_combo.get()
                price = qty * prod['sizes'][sz]
                details = f"{int(qty)} × {sz}"
            
            self.current_order_items.append({"name": name, "details": details, "sub_total": price})
            self.cart_tree.insert("", "end", values=(name, details, f"{price} ج"))
            self.current_total_price += price
            self.update_totals_display()
        except: pass

    def create_cart_tree(self, parent):
        cart_frame = ctk.CTkFrame(parent)
        cart_frame.grid(row=2, column=0, padx=15, pady=5, sticky="nsew")
        cart_frame.grid_columnconfigure(0, weight=1); cart_frame.grid_rowconfigure(0, weight=1)
        
        self.cart_tree = ttk.Treeview(cart_frame, columns=("n","d","p"), show="headings")
        self.cart_tree.heading("n", text="الصنف"); self.cart_tree.heading("d", text="تفاصيل"); self.cart_tree.heading("p", text="السعر")
        self.cart_tree.column("n", width=150); self.cart_tree.column("d", width=100); self.cart_tree.column("p", width=80)
        self.cart_tree.grid(row=0, column=0, sticky="nsew")
        
        sc = ttk.Scrollbar(cart_frame, orient="vertical", command=self.cart_tree.yview)
        self.cart_tree.configure(yscrollcommand=sc.set); sc.grid(row=0, column=1, sticky="ns")
        
        ctk.CTkButton(cart_frame, text="🗑️ حذف صنف", command=self.remove_item, fg_color="#c0392b", height=25, width=100).grid(row=1, column=0, pady=5)

    def remove_item(self):
        sel = self.cart_tree.selection()
        if not sel: return
        try:
            val = self.cart_tree.item(sel[0])['values']
            price = float(str(val[2]).replace(" ج", ""))
            self.cart_tree.delete(sel[0])
            self.current_total_price -= price
            for i, item in enumerate(self.current_order_items):
                if item['name'] == val[0] and item['sub_total'] == price:
                    self.current_order_items.pop(i); break
            self.update_totals_display()
        except: pass
    
    def create_totals_section(self, parent):
        total_frame = ctk.CTkFrame(parent, fg_color="#e9ecef")
        total_frame.grid(row=3, column=0, padx=15, pady=(5, 10), sticky="ew")
        total_frame.grid_columnconfigure(1, weight=1)

        disc_frame = ctk.CTkFrame(total_frame, fg_color="transparent")
        disc_frame.grid(row=0, column=0, columnspan=2, sticky="ew", pady=5, padx=10)
        ctk.CTkLabel(disc_frame, text="الخصم:", font=ctk.CTkFont(size=12)).pack(side="left", padx=5)
        self.discount_entry = ctk.CTkEntry(disc_frame, width=80, justify='center', height=28)
        self.discount_entry.pack(side="left", padx=5)
        self.discount_entry.bind("<KeyRelease>", lambda e: self.update_totals_display())
        
        self.discount_type = ctk.CTkSegmentedButton(disc_frame, values=["مبلغ", "%"], width=60, height=28, command=lambda v: self.update_totals_display())
        self.discount_type.pack(side="left", padx=5)
        self.discount_type.set("مبلغ")

        self.breakdown_label = ctk.CTkLabel(total_frame, text="...", font=ctk.CTkFont(size=12), text_color="gray50")
        self.breakdown_label.grid(row=1, column=0, columnspan=2, sticky="e", pady=(0, 5), padx=10)

        ctk.CTkFrame(total_frame, height=2, fg_color="gray").grid(row=2, column=0, columnspan=2, sticky="ew", pady=5, padx=10)

        ctk.CTkLabel(total_frame, text="الإجمالي النهائي:", font=ctk.CTkFont(size=14, weight="bold")).grid(row=3, column=0, sticky="w", padx=10)
        self.final_total_label = ctk.CTkLabel(total_frame, text="0.00 ج", font=ctk.CTkFont(size=26, weight="bold"), text_color="#27ae60")
        self.final_total_label.grid(row=3, column=1, sticky="e", padx=10, pady=(0,5))
    
    def calculate_finals(self):
        sub = self.current_total_price
        disc = 0
        try:
            val = float(self.discount_entry.get() or 0)
            if self.discount_type.get() == "%": disc = sub * (val / 100)
            else: disc = val
        except: pass
        ship = self.current_shipping_cost
        final = max(0, sub - disc + ship)
        return sub, disc, ship, final

    def update_totals_display(self, event=None):
        sub, disc, ship, final = self.calculate_finals()
        breakdown = f"المجموع: {sub:,.2f}  -  خصم: {disc:,.2f}  +  شحن: {ship:,.2f}"
        self.breakdown_label.configure(text=breakdown)
        self.final_total_label.configure(text=f"{final:,.2f} ج")

    def create_actions_section(self):
        act_frame = ctk.CTkFrame(self.main_frame)
        act_frame.grid(row=2, column=0, columnspan=2, padx=10, pady=10, sticky="ew")
        act_frame.grid_columnconfigure((0,1,2,3), weight=1)
        
        self.save_btn = ctk.CTkButton(act_frame, text="💾 حفظ وإرسال", command=self.save_invoice_only, fg_color="green", height=40)
        self.save_btn.grid(row=0, column=0, padx=5, sticky="ew")
        
        self.txt_btn = ctk.CTkButton(act_frame, text="🧾 نسخ نصي", command=self.generate_final_receipt, fg_color="#1f6aa5", height=40)
        self.txt_btn.grid(row=0, column=1, padx=5, sticky="ew")
        
        self.pdf_btn = ctk.CTkButton(act_frame, text="🖨️ طباعة PDF", command=self.generate_pdf_invoice, fg_color="#9b59b6", height=40)
        self.pdf_btn.grid(row=0, column=2, padx=5, sticky="ew")
        
        ctk.CTkButton(act_frame, text="مسح", command=self.clear_order, fg_color="red", height=40).grid(row=0, column=3, padx=5, sticky="ew")
        
        self.status_lbl = ctk.CTkLabel(act_frame, text="", font=ctk.CTkFont(size=14))
        self.status_lbl.grid(row=1, column=0, columnspan=4, pady=5)

    def load_shipping_rates(self):
        try:
            response = self.supabase.table('shipping_rates').select('region_name, rate').execute()
            if response.data:
                self.shipping_rates = {item['region_name']: float(item['rate']) for item in response.data}
                regions = sorted(self.shipping_rates.keys())
                self.shipping_region_combo.configure(values=["اختر المنطقة..."] + regions)
                self.shipping_region_combo.set("اختر المنطقة...")
            else:
                messagebox.showwarning("تنبيه", "لم يتم العثور على أسعار شحن في قاعدة البيانات.")
        except Exception as e:
            messagebox.showerror("خطأ اتصال", f"فشل تحميل أسعار الشحن: {e}")

    def on_shipping_region_select(self, region):
        if region == "اختر المنطقة...":
            self.current_shipping_cost = 0.0
        else:
            self.current_shipping_cost = self.shipping_rates.get(region, 0.0)
        
        self.shipping_cost_label.configure(text=f"{self.current_shipping_cost:.2f} ج")
        self.update_totals_display()

    def open_shipping_editor(self):
        editor_window = ctk.CTkToplevel(self.parent)
        editor_window.title("تعديل أسعار الشحن")
        editor_window.geometry("500x600")
        editor_window.transient(self.parent)
        editor_window.grab_set()

        main_frame = ctk.CTkFrame(editor_window)
        main_frame.pack(fill="both", expand=True, padx=10, pady=10)
        main_frame.grid_columnconfigure(0, weight=1)
        main_frame.grid_rowconfigure(0, weight=1)

        scroll_frame = ctk.CTkScrollableFrame(main_frame, label_text="المناطق والأسعار الحالية")
        scroll_frame.grid(row=0, column=0, sticky="nsew", columnspan=2)
        scroll_frame.grid_columnconfigure(1, weight=1)

        rate_entries = {}
        for i, (region, rate) in enumerate(self.shipping_rates.items()):
            ctk.CTkLabel(scroll_frame, text=region).grid(row=i, column=0, padx=10, pady=5, sticky="w")
            entry = ctk.CTkEntry(scroll_frame, justify='center')
            entry.insert(0, str(rate))
            entry.grid(row=i, column=1, padx=10, pady=5, sticky="ew")
            rate_entries[region] = entry
        
        add_frame = ctk.CTkFrame(main_frame)
        add_frame.grid(row=1, column=0, columnspan=2, sticky="ew", pady=10)
        add_frame.grid_columnconfigure(1, weight=1)
        
        ctk.CTkLabel(add_frame, text="إضافة منطقة جديدة:").grid(row=0, column=0, columnspan=2, padx=10, pady=(5,0))
        new_region_entry = ctk.CTkEntry(add_frame, placeholder_text="اسم المنطقة")
        new_region_entry.grid(row=1, column=0, padx=10, pady=5, sticky="ew")
        new_rate_entry = ctk.CTkEntry(add_frame, placeholder_text="السعر")
        new_rate_entry.grid(row=1, column=1, padx=10, pady=5, sticky="ew")
        
        def save_changes():
            try:
                for region, entry in rate_entries.items():
                    new_rate = float(entry.get())
                    if new_rate != self.shipping_rates[region]:
                        self.supabase.table('shipping_rates').update({'rate': new_rate}).eq('region_name', region).execute()

                new_region = new_region_entry.get().strip()
                new_rate_str = new_rate_entry.get().strip()
                if new_region and new_rate_str:
                    new_rate = float(new_rate_str)
                    self.supabase.table('shipping_rates').insert({'region_name': new_region, 'rate': new_rate}).execute()

                messagebox.showinfo("نجاح", "تم حفظ التغييرات بنجاح!")
                editor_window.destroy()
                self.load_shipping_rates()
            except Exception as e:
                messagebox.showerror("خطأ", f"فشل حفظ التغييرات: {e}")

        btn_frame = ctk.CTkFrame(main_frame, fg_color="transparent")
        btn_frame.grid(row=2, column=0, columnspan=2, sticky="ew")
        btn_frame.grid_columnconfigure((0,1), weight=1)
        ctk.CTkButton(btn_frame, text="حفظ التغييرات", command=save_changes).grid(row=0, column=0, padx=5, pady=5, sticky="ew")
        ctk.CTkButton(btn_frame, text="إلغاء", command=editor_window.destroy, fg_color="gray").grid(row=0, column=1, padx=5, pady=5, sticky="ew")

    # === دوال التعامل مع العملاء ===
    
    def refresh_customers_dropdown(self):
        """جلب العملاء من جدول customers مباشرة"""
        try:
            # يجب أن يكون العمود customer_phone_2 موجودًا في جدول customers
            r = self.supabase.table('customers').select('customer_id, name, phone, customer_phone_2').execute()
            # تخزين (ID, Name, Phone1, Phone2)
            self.customer_list = [(c['customer_id'], c['name'], c.get('phone', ''), c.get('customer_phone_2', '')) for c in r.data]
        except Exception as e:
            print(f"Error fetching customers: {e}")
            messagebox.showerror("خطأ تحميل العملاء", f"فشل تحميل العملاء: تأكد من وجود عمود customer_phone_2 في جدول customers. الخطأ: {e}")
            self.customer_list = []
            
    def on_customer_search(self, e):
        """البحث في القائمة المحلية"""
        t = self.customer_search_entry.get().lower()
        filtered = []
        for c in self.customer_list:
            cid, name, phone, phone_2 = c[0], c[1], c[2], c[3]
            if t in str(cid).lower() or t in str(name).lower() or t in str(phone) or t in str(phone_2):
                filtered.append(f"ID:{cid} - {name}")
        
        self.customer_combobox.configure(values=["عميل جديد..."] + filtered)

    def on_invoice_customer_select(self, val):
        """عند اختيار عميل من القائمة"""
        if "ID:" in val:
            parts = val.split(" - ")
            cid = parts[0].replace("ID:", "").strip()
            self.selected_customer = cid
            
            selected_cust_data = next((c for c in self.customer_list if c[0] == cid), None)
            
            if selected_cust_data:
                self.customer_name_entry.delete(0,'end'); self.customer_name_entry.insert(0, selected_cust_data[1])
                self.customer_phone_entry.delete(0,'end'); self.customer_phone_entry.insert(0, selected_cust_data[2] or "")
                
                # تصفير حقول العنوان والرقم الثاني قبل الملء
                self.customer_address_entry.delete(0,'end')
                self.customer_phone_2_entry.delete(0,'end')

                # محاولة جلب العنوان والرقم الثاني من جدول العملاء مباشرةً
                try:
                    r = self.supabase.table('customers').select('address, customer_phone_2').eq('customer_id', cid).single().execute()
                    
                    if r.data:
                        if r.data.get('address'):
                            self.customer_address_entry.insert(0, r.data['address'])
                        if r.data.get('customer_phone_2'): # <== تم التأكد من استخدام customer_phone_2
                            self.customer_phone_2_entry.insert(0, r.data['customer_phone_2'])
                except Exception as e:
                     print(f"Error fetching customer details: {e}")
                     pass
        else:
            self.selected_customer = None
            self.customer_name_entry.delete(0,'end')
            self.customer_phone_entry.delete(0,'end')
            self.customer_phone_2_entry.delete(0, 'end')
            self.customer_address_entry.delete(0,'end')
            self.customer_notes_entry.delete(0, 'end')

    # === دالة الحفظ (تضمن الحفظ في كلا الجدولين) ===
    
    def _save_to_db(self):
        c_name = self.customer_name_entry.get().strip()
        c_phone = self.customer_phone_entry.get().strip() or None 
        c_phone_2 = self.customer_phone_2_entry.get().strip() or None 
        c_address = self.customer_address_entry.get().strip()
        
        final_customer_id = self.selected_customer

        # 1. تحديث/إنشاء سجل العميل
        if not final_customer_id:
            if c_phone:
                check = self.supabase.table('customers').select('customer_id').eq('phone', c_phone).execute()
                if check.data:
                    final_customer_id = check.data[0]['customer_id']
            
            if not final_customer_id:
                new_cust_data = {
                    "name": c_name,
                    "phone": c_phone,
                    "customer_phone_2": c_phone_2, # <== حفظ في جدول CUSTOMERS
                    "address": c_address
                }
                res = self.supabase.table('customers').insert(new_cust_data).execute()
                if res.data:
                    final_customer_id = res.data[0]['customer_id']

        # 2. حفظ الفاتورة
        sub, disc, ship, final = self.calculate_finals()
        
        inv_data = {
            "customer_id": final_customer_id, 
            "customer_name": c_name,          
            "customer_phone": c_phone,
            "customer_phone_2": c_phone_2, # <== حفظ في جدول INVOICES
            "customer_address": c_address,
            "invoice_date": datetime.now().isoformat(),
            "sub_total": sub,
            "discount_amount": disc,
            "shipping_cost": ship,
            "final_total": final,
            "status": "(جديد)",
            "notes": self.customer_notes_entry.get().strip()
        }
        
        res = self.supabase.table('invoices').insert(inv_data).execute()
        new_id = res.data[0]['invoice_id']
        
        # 3. حفظ المنتجات
        items = []
        for i in self.current_order_items:
            items.append({
                "invoice_id": new_id, "product_name": i['name'],
                "details": i['details'], "sub_total": i['sub_total']
            })
        self.supabase.table('invoice_items').insert(items).execute()
        self._deduct_inventory(items)
        
        self.refresh_customers_dropdown()
        
        return new_id

    def _deduct_inventory(self, items):
        for i in items:
            try:
                name = i['product_name']; details = i['details']; qty = 0; sku = name
                if "×" in details:
                    qty = int(float(details.split("×")[0].strip()))
                    sku = f"{name} - {details.split('×')[1].strip()}"
                elif "جم" in details:
                    qty = int(re.search(r'(\d+)', details).group(1))
                
                r = self.supabase.table('inventory').select('stock_level').eq('item_sku', sku).execute()
                if r.data:
                    cur = r.data[0]['stock_level']
                    self.supabase.table('inventory').update({'stock_level': cur - qty}).eq('item_sku', sku).execute()
            except: pass

    def save_invoice_only(self):
        if not self.validate(): return
        self.save_btn.configure(state="disabled")
        self.show_msg("جاري الحفظ...", "blue")
        
        def task():
            try:
                inv_id = self._save_to_db()
                self.send_invoice_to_telegram(inv_id)
                self.main_frame.after(0, lambda: self.on_success(inv_id))
            except Exception as e:
                print(f"ERROR in save_invoice_only: {e}")
                self.main_frame.after(0, lambda: self.show_msg(f"خطأ: فشل حفظ الفاتورة", "red"))
            finally:
                self.main_frame.after(0, lambda: self.save_btn.configure(state="normal"))
        
        threading.Thread(target=task, daemon=True).start()
        
    def generate_final_receipt(self):
        if not self.validate(): return
        self.show_msg("جاري الحفظ...", "blue"); self.txt_btn.configure(state="disabled")
        def task():
            try:
                inv_id = self._save_to_db()
                self.send_invoice_to_telegram(inv_id)
                self.main_frame.after(0, lambda: self._show_popup(inv_id))
            except Exception as e:
                self.main_frame.after(0, lambda: self.show_msg(f"خطأ: {e}", "red"))
            finally: self.main_frame.after(0, lambda: self.txt_btn.configure(state="normal"))
        threading.Thread(target=task, daemon=True).start()

    def _show_popup(self, inv_id):
        txt = self._format_text(inv_id)
        win = ctk.CTkToplevel(self.parent); win.title("نسخ الفاتورة"); win.geometry("400x600")
        box = ctk.CTkTextbox(win, font=ctk.CTkFont(family="Courier", size=14)); box.pack(fill="both", expand=True, padx=10, pady=10)
        box.insert("1.0", txt)
        def copy(): win.clipboard_clear(); win.clipboard_append(txt); self.show_msg("تم النسخ", "green"); win.destroy()
        ctk.CTkButton(win, text="نسخ", command=copy).pack(pady=10)
        self.on_success(inv_id)

    def _format_text(self, inv_id):
        sub, disc, ship, final = self.calculate_finals()
        
        customer_phone_2 = self.customer_phone_2_entry.get().strip()

        t = f"🧾 فاتورة #{inv_id}\n📅 {datetime.now().strftime('%Y-%m-%d')}\n"
        t += f"👤 {self.customer_name_entry.get()}\n"
        t += f"📞 {self.customer_phone_entry.get()}"
        if customer_phone_2:
            t += f" / {customer_phone_2}"
        t += "\n"
        t += f"📍 {self.customer_address_entry.get()}\n"
        
        notes = self.customer_notes_entry.get().strip()
        if notes:
            t += f"📝 ملاحظات: {notes}\n"

        t += "-"*20 + "\n"
        for i in self.current_order_items: t += f"* {i['name']} ({i['details']}) = {i['sub_total']}ج\n"
        t += "-"*20 + "\n"
        t += f"المجموع: {sub:.2f} ج\n"
        if disc>0: t += f"خصم: -{disc:.2f} ج\n"
        if ship>0: t += f"شحن: +{ship:.2f} ج\n"
        t += f"الإجمالي: {final:.2f} ج"
        return t

    def generate_pdf_invoice(self):
        if not self.validate(): return
        if not PDF_AVAILABLE: messagebox.showerror("خطأ", "مكتبة الطباعة غير متوفرة."); return
        self.show_msg("جاري PDF...", "blue"); self.pdf_btn.configure(state="disabled")
        def task():
            try:
                inv_id = self._save_to_db()
                self.send_invoice_to_telegram(inv_id)
                self._make_pdf(inv_id)
                self.main_frame.after(0, lambda: self.on_success(inv_id))
            except Exception as e: self.main_frame.after(0, lambda: self.show_msg(f"خطأ: {e}", "red"))
            finally: self.main_frame.after(0, lambda: self.pdf_btn.configure(state="normal"))
        threading.Thread(target=task, daemon=True).start()

    def _make_pdf(self, inv_id):
        try:
            base = sys._MEIPASS if getattr(sys, 'frozen', False) else os.path.dirname(os.path.abspath(__file__))
            with open(os.path.join(base, "template.html"), 'r', encoding='utf-8') as f: html = f.read()
            
            rows = "".join([f"<tr><td>{i['name']}</td><td>{i['details']}</td><td>{i['sub_total']} ج</td></tr>" for i in self.current_order_items])
            sub, disc, ship, final = self.calculate_finals()
            
            phone_1 = self.customer_phone_entry.get()
            phone_2 = self.customer_phone_2_entry.get().strip()
            phone_display = f"{phone_1} / {phone_2}" if phone_2 else phone_1
            
            html = html.replace("{{invoice_id}}", str(inv_id)).replace("{{invoice_date}}", datetime.now().strftime("%Y-%m-%d"))
            html = html.replace("{{customer_name}}", self.customer_name_entry.get()).replace("{{customer_phone}}", phone_display).replace("{{customer_address}}", self.customer_address_entry.get())
            html = html.replace("{{items_table_rows}}", rows).replace("{{sub_total}}", f"{sub:.2f} ج").replace("{{final_total}}", f"{final:.2f} ج")
            
            extra = ""
            if disc > 0: extra += f'<tr class="summary"><td>خصم:</td><td>-{disc:.2f} ج</td></tr>'
            if ship > 0: extra += f'<tr class="summary"><td>شحن:</td><td>+{ship:.2f} ج</td></tr>'
            html = html.replace("{{discount_section}}", extra)

            notes_text = self.customer_notes_entry.get().strip()
            notes_html = f'<div class="notes-section"><p><strong>📝 ملاحظات:</strong> {notes_text}</p></div>' if notes_text else ""
            html = html.replace("{{notes_section}}", notes_html)
            
            if os.path.exists(os.path.join(base, "logo.png")):
                html = html.replace("logo.png", pathlib.Path(os.path.join(base, "logo.png")).resolve().as_uri())
                
            fn = f"invoice_{inv_id}.pdf"
            HTML(string=html, base_url=base).write_pdf(fn)
            try: os.startfile(fn)
            except: pass
        except Exception as e: print(e)

    def send_invoice_to_telegram(self, inv_id):
        try:
            sub, disc, ship, final = self.calculate_finals()
            items_txt = ""
            for idx, item in enumerate(self.current_order_items, 1):
                items_txt += f"<b>{idx}. {item['name']}</b>\n   └ {item['details']} = {item['sub_total']} ج\n"
            
            money = f"💰 <b>المجموع:</b> {sub:,.2f} ج\n"
            if disc > 0: money += f"🏷️ <b>الخصم:</b> -{disc:,.2f} ج\n"
            if ship > 0: money += f"🚚 <b>الشحن:</b> +{ship:,.2f} ج\n"
            money += f"💎 <b>الإجمالي النهائي: {final:,.2f} ج</b>"

            notes = self.customer_notes_entry.get().strip()
            notes_section = f"📝 <b>ملاحظات:</b> {notes}\n────────────────\n" if notes else ""

            phone_1 = self.customer_phone_entry.get()
            phone_2 = self.customer_phone_2_entry.get().strip()
            
            phone_display = phone_1
            if phone_2:
                phone_display += f" / {phone_2}"
            
            msg = f"""
🧾 <b>فاتورة جديدة #{inv_id}</b>
📅 <i>{datetime.now().strftime('%Y-%m-%d %H:%M')}</i>
────────────────
👤 <b>العميل:</b> {self.customer_name_entry.get()}
📱 <b>الهاتف:</b> {phone_display}
📍 <b>العنوان:</b> {self.customer_address_entry.get()}
────────────────
{notes_section}🛒 <b>المنتجات:</b>
{items_txt}
────────────────
{money}
"""
            requests.post(f"https://api.telegram.org/bot{self.TELEGRAM_BOT_TOKEN}/sendMessage", 
                          json={"chat_id": self.TELEGRAM_CHAT_ID, "text": msg, "parse_mode": "HTML"})
        except: pass

    def validate(self):
        # 1. التحقق من اسم العميل
        if not self.customer_name_entry.get(): 
            self.show_msg("ادخل اسم العميل", "red"); return False
        
        # 2. التحقق من السلة
        if not self.current_order_items: 
            self.show_msg("السلة فارغة", "red"); return False
        
        # 3. التحقق من تكلفة الشحن والمنطقة
        sub, disc, ship, final = self.calculate_finals()
        if self.current_shipping_cost == 0.0 and self.shipping_region_combo.get() == "اختر المنطقة...":
            if final > 0 and self.customer_address_entry.get().strip(): 
                self.show_msg("يرجى اختيار منطقة الشحن أو إدخال التكلفة", "red")
                return False

        return True

    def clear_order(self):
        self.current_order_items = []; self.current_total_price = 0; self.current_shipping_cost = 0
        self.cart_tree.delete(*self.cart_tree.get_children())
        self.discount_entry.delete(0, 'end')
        self.shipping_cost_label.configure(text="0.00 ج")
        self.shipping_region_combo.set("اختر المنطقة...")
        self.update_totals_display()
        self.customer_name_entry.delete(0,'end')
        self.customer_phone_entry.delete(0,'end')
        self.customer_phone_2_entry.delete(0,'end')
        self.customer_address_entry.delete(0,'end')
        self.customer_notes_entry.delete(0, 'end')
        self.selected_customer = None 

    def show_msg(self, msg, color):
        self.status_lbl.configure(text=msg, text_color=color)
        self.parent.after(3000, lambda: self.status_lbl.configure(text=""))

    def on_success(self, id):
        self.show_msg(f"✅ تم (فاتورة {id})", "green")
        self.clear_order()
        self.update_invoice_id_label()

    # --- الدوال الخاصة بالتحديث التلقائي ---

    def start_id_auto_refresh(self):
        """بدء عملية التحديث التلقائي كل 10 ثواني"""
        self.main_frame.after(10000, self.start_id_auto_refresh)
        self.update_invoice_id_label()

    def update_invoice_id_label(self):
        threading.Thread(target=self._fetch_latest_id, daemon=True).start()

    def _fetch_latest_id(self):
        try:
            r = self.supabase.table('invoices').select('invoice_id').order('invoice_id', desc=True).limit(1).execute()
            n = r.data[0]['invoice_id'] + 1 if r.data else 1
            if hasattr(self, 'next_invoice_id_label'):
                self.main_frame.after(0, lambda: self.next_invoice_id_label.configure(text=f"#{n}"))
        except Exception:
            pass