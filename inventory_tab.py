import customtkinter as ctk
from tkinter import messagebox, simpledialog
import threading

# ==============================================================================
# 📦 قائمة المنتجات (موجودة هنا ليكون الملف مستقلاً تماماً عن main.py)
# ==============================================================================
PRODUCTS_LIST = [
    # --- منتجات النحل (بالجرام) ---
    {"name": "حبوب لقاح", "type": "gram", "price_per_gram": 10},
    {"name": "غذاء ملكات بلدي", "type": "gram", "price_per_gram": 35},
    {"name": "بروبوليس تركيز عالي", "type": "gram", "price_per_gram": 15},
    {"name": "طلع نخيل بيور", "type": "gram", "price_per_gram": 15},

    # --- عسل النحل (بالعبوة) ---
    {"name": "عسل موالح نقي", "type": "unit", "sizes": {"920جم": 350, "450جم": 180}},
    {"name": "عسل برسيم فاتح", "type": "unit", "sizes": {"920جم": 300, "450جم": 160}},
    {"name": "عسل برسيم غامق", "type": "unit", "sizes": {"920جم": 350, "450جم": 180}},
    {"name": "عسل شمر نقي", "type": "unit", "sizes": {"920جم": 600, "450جم": 320}},
    {"name": "عسل سدر مصري فاخر", "type": "unit", "sizes": {"920جم": 1200, "450جم": 650}},
    {"name": "شمع العسل الطبيعي", "type": "unit", "sizes": {"500جم": 175, "250جم": 90}},

    # --- التمور ---
    {"name": "تمر الوادي نص جاف", "type": "unit", "sizes": {"1 كجم": 110}},
    
    # --- زيتون وفلفل ---
    {"name": "زيتون أخضر سليم", "type": "unit", "sizes": {"370جم": 65, "720جم": 110}},
    {"name": "زيتون مخلي", "type": "unit", "sizes": {"370جم": 75, "720جم": 120}},
    {"name": "زيتون شرائح", "type": "unit", "sizes": {"370جم": 75, "720جم": 120}},
    {"name": "زيتون دولسي (الطعم الريفي)", "type": "unit", "sizes": {"370جم": 65, "720جم": 110}},
    {"name": "زيتون كلاماتا (يوناني فاخر)", "type": "unit", "sizes": {"370جم": 100, "720جم": 165}},
    {"name": "فلفل هلابينو طبيعي", "type": "unit", "sizes": {"370جم": 35, "720جم": 55}},

    # --- زيوت ---
    {"name": "زيت زيتون بكر ممتاز 500 مل", "type": "unit", "sizes": {"500 مل": 475}},
]

# تحويل القائمة لقاموس ليسهل البحث عن الأسعار
PRODUCTS_DICT = {item['name']: item for item in PRODUCTS_LIST}

# ==============================================================================
# 🛠️ كلاس إدارة المخزون (The Inventory Manager)
# ==============================================================================
class InventoryTab:
    def __init__(self, parent_frame, supabase_client):
        self.frame = parent_frame
        self.supabase = supabase_client
        
        # متغيرات واجهة المستخدم
        self.inv_stat_count = None
        self.inv_stat_value = None
        self.inv_stat_alert = None
        self.inv_list_frame = None
        self.inv_search_entry = None
        
        # بناء الواجهة
        self._setup_ui()
        
        # تشغيل المزامنة والتحميل (تلقائياً عند الفتح)
        self.frame.after(500, self.sync_and_load)

    def _setup_ui(self):
        """بناء واجهة البطاقات التفاعلية (Dashboard Style)"""
        self.frame.grid_columnconfigure(0, weight=1)
        self.frame.grid_rowconfigure(2, weight=1) # منطقة القائمة تتمدد

        # --- 1. لوحة الإحصائيات العلوية (HUD) ---
        stats_frame = ctk.CTkFrame(self.frame, fg_color="transparent")
        stats_frame.grid(row=0, column=0, padx=20, pady=(20, 10), sticky="ew")
        stats_frame.grid_columnconfigure((0, 1, 2), weight=1)

        def create_card(parent, title, value, icon, color, col):
            card = ctk.CTkFrame(parent, fg_color=color, corner_radius=12)
            card.grid(row=0, column=col, padx=5, sticky="ew")
            inner = ctk.CTkFrame(card, fg_color="transparent")
            inner.pack(padx=15, pady=15, expand=True, fill="both")
            ctk.CTkLabel(inner, text=icon, font=ctk.CTkFont(size=32)).pack(side="left", padx=(0, 15))
            txt_f = ctk.CTkFrame(inner, fg_color="transparent")
            txt_f.pack(side="left", fill="x")
            ctk.CTkLabel(txt_f, text=title, font=ctk.CTkFont(size=12, weight="bold"), text_color="#ddd").pack(anchor="w")
            lbl = ctk.CTkLabel(txt_f, text=value, font=ctk.CTkFont(size=22, weight="bold"), text_color="white")
            lbl.pack(anchor="w")
            return lbl

        self.inv_stat_count = create_card(stats_frame, "إجمالي الأصناف", "...", "📦", "#2c3e50", 0)
        self.inv_stat_value = create_card(stats_frame, "قيمة المخزون (سعر البيع)", "...", "💰", "#27ae60", 1)
        self.inv_stat_alert = create_card(stats_frame, "نواقص (يحتاج شراء)", "...", "🚨", "#c0392b", 2)

        # --- 2. شريط الأدوات والبحث ---
        toolbar = ctk.CTkFrame(self.frame, fg_color="transparent", height=50)
        toolbar.grid(row=1, column=0, padx=20, pady=(0, 10), sticky="ew")
        
        # زر تحديث
        ctk.CTkButton(toolbar, text="🔄 تحديث البيانات", command=self.sync_and_load, 
                      fg_color="#d35400", hover_color="#a04000", width=140, height=35).pack(side="left")

        # مربع البحث
        self.inv_search_entry = ctk.CTkEntry(toolbar, placeholder_text="🔍 ابحث عن منتج...", width=300, height=35, justify="right")
        self.inv_search_entry.pack(side="right", padx=10)
        self.inv_search_entry.bind("<KeyRelease>", lambda e: self.populate_inventory_tab(self.inv_search_entry.get()))

        # --- 3. منطقة العرض (Scrollable Cards) ---
        self.inv_list_frame = ctk.CTkScrollableFrame(self.frame, fg_color="transparent")
        self.inv_list_frame.grid(row=2, column=0, padx=20, pady=(0, 20), sticky="nsew")

    # ----------------------------------------------------------------
    # المنطق (Logic) - المزامنة والتحميل
    # ----------------------------------------------------------------

    def sync_and_load(self):
        """مزامنة القائمة المحلية مع قاعدة البيانات ثم التحميل"""
        threading.Thread(target=self._backend_sync_process, daemon=True).start()

    def _backend_sync_process(self):
        """
        (العملية الخلفية)
        1. تأكد أن كل المنتجات في PRODUCTS_LIST موجودة في جدول inventory.
        2. إذا لم تكن موجودة، قم بإنشائها بمخزون 0.
        3. حمل البيانات للعرض.
        """
        try:
            # --- 1. المزامنة (Sync) ---
            # تجهيز القائمة المتوقعة من الكود المحلي
            expected_items = []
            for product in PRODUCTS_LIST:
                name = product['name']
                if product['type'] == 'unit':
                    for size in product['sizes'].keys():
                        # SKU = "الاسم - الحجم"
                        expected_items.append({
                            "item_sku": f"{name} - {size}",
                            "product_name": name,
                            "variation": size,
                            "stock_level": 0 # افتراضي للجديد
                        })
                elif product['type'] == 'gram':
                     # SKU = "الاسم"
                     expected_items.append({
                        "item_sku": name,
                        "product_name": name,
                        "variation": "بالجرام",
                        "stock_level": 0
                    })
            
            # Upsert: إدخال الجديد، وتجاهل الموجود (on_conflict ignore)
            self.supabase.table('inventory').upsert(expected_items, on_conflict='item_sku', ignore_duplicates=True).execute()

            # --- 2. التحميل (Load) ---
            # بعد المزامنة، نطلب تحديث الواجهة
            self.frame.after(0, lambda: self.populate_inventory_tab(self.inv_search_entry.get()))

        except Exception as e:
            print(f"Sync Error: {e}")

    def populate_inventory_tab(self, filter_text=""):
        """جلب البيانات من القاعدة ورسم البطاقات"""
        # تنظيف القائمة
        for w in self.inv_list_frame.winfo_children(): w.destroy()
        
        def fetch():
            try:
                response = self.supabase.table('inventory').select("*").order("product_name").execute()
                data = response.data or []
                
                # حسابات الإحصائيات
                t_count = 0
                t_val = 0.0
                t_alert = 0
                display_items = []

                for item in data:
                    name = item.get('product_name', 'Unknown')
                    var = item.get('variation', '')
                    sku = item.get('item_sku', '')
                    stock = int(item.get('stock_level', 0))
                    
                    # الحصول على السعر من القائمة المحلية
                    price = 0
                    info = PRODUCTS_DICT.get(name)
                    u_type = 'unit'
                    
                    if info:
                        u_type = info['type']
                        if u_type == 'gram': price = info['price_per_gram']
                        elif u_type == 'unit' and var in info['sizes']: price = info['sizes'][var]
                    
                    t_count += 1
                    t_val += stock * price
                    
                    # حد الخطر (1000 جرام أو 5 قطع)
                    limit = 1000 if u_type == 'gram' else 5
                    is_low = stock < limit
                    if is_low: t_alert += 1
                    
                    # الفلترة
                    if filter_text and filter_text.lower() not in f"{name} {var}".lower():
                        continue
                        
                    display_items.append({
                        "sku": sku, "name": name, "var": var, 
                        "stock": stock, "price": price, "is_low": is_low, "type": u_type
                    })
                
                self.frame.after(0, lambda: self._render_ui(display_items, t_count, t_val, t_alert))

            except Exception as e:
                print(f"Fetch Error: {e}")

        threading.Thread(target=fetch, daemon=True).start()

    def _render_ui(self, items, count, val, alert):
        self.inv_stat_count.configure(text=str(count))
        self.inv_stat_value.configure(text=f"{val:,.0f} ج")
        self.inv_stat_alert.configure(text=str(alert))

        if not items:
            ctk.CTkLabel(self.inv_list_frame, text="لا توجد نتائج.", font=ctk.CTkFont(size=16)).pack(pady=20)
            return

        for item in items:
            self._create_card_row(item)

    def _create_card_row(self, item):
        """رسم بطاقة المنتج"""
        bg = "#2b2b2b" if not item['is_low'] else "#3c1515"
        border = "gray" if not item['is_low'] else "#e74c3c"
        
        row = ctk.CTkFrame(self.inv_list_frame, fg_color=bg, border_width=1, border_color=border, corner_radius=8)
        row.pack(fill="x", pady=4, padx=5)
        row.grid_columnconfigure(2, weight=1)

        # أيقونة
        icon = "⚖️" if item['type'] == 'gram' else "📦"
        ctk.CTkLabel(row, text=icon, font=ctk.CTkFont(size=20)).grid(row=0, column=0, padx=15, pady=10)

        # تفاصيل
        info = ctk.CTkFrame(row, fg_color="transparent")
        info.grid(row=0, column=1, sticky="w", padx=5)
        ctk.CTkLabel(info, text=item['name'], font=ctk.CTkFont(size=15, weight="bold")).pack(anchor="w")
        
        det = f"{item['var']}  |  السعر: {item['price']} ج"
        if item['is_low']: det += "  ⚠️ منخفض"
        ctk.CTkLabel(info, text=det, font=ctk.CTkFont(size=12), text_color="silver").pack(anchor="w")

        # تحكم
        ctrl = ctk.CTkFrame(row, fg_color="transparent")
        ctrl.grid(row=0, column=3, padx=15, sticky="e")

        # زر (-)
        ctk.CTkButton(ctrl, text="-", width=35, height=35, fg_color="#c0392b", hover_color="#a93226",
                      font=ctk.CTkFont(size=16, weight="bold"),
                      command=lambda: self._quick_update(item, -1)).pack(side="left", padx=5)

        # رقم الكمية
        col = "#e74c3c" if item['is_low'] else "#27ae60"
        ctk.CTkLabel(ctrl, text=str(item['stock']), font=ctk.CTkFont(size=18, weight="bold"), 
                     fg_color=col, corner_radius=6, width=60, height=30).pack(side="left", padx=5)

        # زر (+)
        ctk.CTkButton(ctrl, text="+", width=35, height=35, fg_color="#27ae60", hover_color="#2ecc71",
                      font=ctk.CTkFont(size=16, weight="bold"),
                      command=lambda: self._quick_update(item, 1)).pack(side="left", padx=5)
        
        # زر تعديل
        ctk.CTkButton(ctrl, text="✎", width=35, height=35, fg_color="#f39c12", text_color="black",
                      font=ctk.CTkFont(size=16),
                      command=lambda: self._manual_edit(item)).pack(side="left", padx=(10,0))

    # ----------------------------------------------------------------
    # التفاعلات (Actions)
    # ----------------------------------------------------------------

    def _quick_update(self, item, change):
        """تحديث سريع (+1 / -1)"""
        new_val = item['stock'] + change
        if new_val < 0: return
        self._save_db(item['sku'], new_val)

    def _manual_edit(self, item):
        """تحديث يدوي برقم"""
        dialog = ctk.CTkInputDialog(text=f"المخزون الجديد لـ:\n{item['name']} ({item['var']})", title="جرد يدوي")
        val = dialog.get_input()
        if val and val.isdigit():
            self._save_db(item['sku'], int(val))

    def _save_db(self, sku, val):
        def task():
            try:
                self.supabase.table('inventory').update({'stock_level': val}).eq('item_sku', sku).execute()
                self.frame.after(0, lambda: self.populate_inventory_tab(self.inv_search_entry.get()))
            except Exception as e:
                print(f"Update Error: {e}")
        threading.Thread(target=task, daemon=True).start()