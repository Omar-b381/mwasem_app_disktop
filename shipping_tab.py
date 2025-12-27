import customtkinter as ctk
from tkinter import messagebox
import os
import re
from datetime import datetime
import pandas as pd
import threading

class ShippingTab:
    def __init__(self, parent_frame, supabase_client):
        self.frame = parent_frame
        self.supabase = supabase_client
        
        # قاموس شامل لخرائط المدن والمحافظات بناءً على بياناتك
        self.egypt_mapping = {
            "القاهرة": ["15 مايو", "الأزبكية", "الأميرية", "البساتين", "التبين", "الجمالية", "الخليفة", "الدرب الأحمر", "الرحاب", "الزاوية الحمراء", "الزمالك", "الزيتون", "السلام", "السيدة زينب", "الشرابية", "الشروق", "العاصمة الادارية", "التجمع الاول", "القطامية", "المرج", "المطرية", "المعادي", "المقطم", "المنيل", "النزهة", "الوايلي", "بدر", "بولاق", "جاردن سيتي", "حدائق القبة", "حلوان", "دار السلام", "شبرا مصر", "شيراتون", "طرة", "عين شمس", "مدينة نصر", "مدينتي", "مصر الجديدة", "مصر القديمة", "منشية ناصر", "وسط البلد", "التجمع الثالث", "التجمع الخامس", "جسر السويس", "مدينة المستقبل", "حمامات القبة", "العباسية", "غمرة", "مسطرد"],
            "الجيزة": ["6 اكتوبر", "الشيخ زايد", "ابو رواش", "الدقي", "العجوزة", "المهندسين", "الهرم", "فيصل", "العمرانية", "بولاق الدكرور", "ارض اللواء", "حى الجيزة", "امبابة", "الوراق", "كرداسة", "أوسيم", "البدرشين", "العياط", "الصف", "منشية القناطر", "حدائق الاهرام"],
            "الاسكندرية": ["ابو قير", "ابيس", "الابراهيمية", "الازاريطة", "البيطاش", "الجمرك", "الحضرة", "الدخيلة", "الساحل الشمالي", "السلسلة", "السيوف", "الشاطبي", "العامرية", "العجمي", "العصافرة", "العطارين", "القباري", "اللبان", "المعمورة", "المكس", "المنتزة", "المندرة", "المنشية", "الورديان", "باب شرق", "باكوس", "بحري", "برج العرب", "بولكلي", "جاناكليس", "جليم", "خورشيد", "راس التين", "زيزينيا", "سابا باشا", "سان استيفانو", "سموحة", "سيدي بشر", "سيدي جابر", "فلمنج", "ڤيكتوريا", "كرموز", "كوم الدكة", "كوم الشقافة", "كينج ماريوت", "لوران", "محرم بك", "محطة الرمل", "مرغم", "ميامي", "مينا البصل"],
            "القليوبية": ["العبور", "الخانكة", "القناطر الخيرية", "بنها", "شبرا الخيمة", "شبين القناطر", "طوخ", "قليوب", "كفر شكر"],
            "الاسماعيلية": ["ابوصوير", "الاسماعيلية", "التل الكبير", "القصاصين", "القنطرة شرق", "القنطرة غرب", "فايد"],
            "الاقصر": ["مدينة الاقصر", "مدينة الاقصر الجديدة", "مدينة طيبة الجديدة", "مركز الزينية", "مركز البياضية", "مركز القرنة", "مركز ارمنت", "مركز الطود", "مركز اسنا"],
            "البحر_الاحمر": ["الغردقة", "القصير", "راس غارب", "سفاجا", "شلاتين", "مرسي علم"],
            "البحيرة": ["ابو المطامير", "ابو حمص", "ادكو", "الدلنجات", "الرحمانية", "المحمودية", "النوبارية الجديدة", "ايتاي البارود", "حوش عيسي", "دمنهور", "رشيد", "شبراخيت", "كفر الدوار", "كوم حمادة", "وادي النطرون"],
            "الدقهلية": ["المنزلة", "الجمالية - الدقهلية", "دكرنس", "ميت غمر", "جمصة", "اجا", "بلقاس", "السنبلاوين", "شربين", "طلخا", "المنصورة", "منية النصر", "بني عبيد", "ميت سلسيل", "الكردي", "تمي الامديد", "المطرية - الدقهلية", "نبروه"],
            "السويس": ["حي السويس", "حي الاربعين", "حي عتاقة", "حي الجناين", "حي فيصل"],
            "الشرقية": ["فاقوس", "ابو حماد", "ابو كبير", "اولاد صقر", "بلبيس", "الحسينية", "ديرب نجم", "الزقازيق", "الصالحية", "العاشر من رمضان", "كفر صقر", "منيا القمح", "ههيا", "مشتول السوق", "الابراهيمية", "القرين", "القنايات"],
            "الغربية": ["طنطا", "المحلة الكبري", "السنطة", "بسيون", "كفر الزيات", "قطور", "سمنود", "زفتي"],
            "الفيوم": ["الفيوم", "سنورس", "ابشواي", "اطسا", "طامية", "يوسف الصديق"],
            "المنوفية": ["السادات", "الباجور", "الشهداء", "أشمون", "بركة السبع", "تلا", "سرس الليان", "شبين الكوم", "قويسنا", "منوف"],
            "المنيا": ["ابو قرقاص", "العدوة", "المنيا", "المنيا الجديدة", "بني مزار", "دير مواس", "سمالوط", "مطاي", "مغاغة", "ملوي"],
            "الوادي_الجديد": ["الداخلة", "الخارجة", "الفرافرة", "مركز باريس"],
            "اسوان": ["ابو سمبل", "ادفو", "اسوان", "البصيلية", "الرديسية", "السباعية", "دراو", "كلابشة", "كوم امبو", "نصر النوبة"],
            "اسيوط": ["ابنوب", "ابو تيج", "اسيوط", "اسيوط الجديدة", "البداري", "الغنايم", "الفتح", "القوصية", "ديروط", "ساحل سليم", "صدفا", "منفلوط"],
            "بني_سويف": ["الفشن", "الواسطي", "اهناسيا", "ببا", "بني سويف", "بني سويف الجديدة", "سمسطا", "ناصر(الشناوية)"],
            "بورسعيد": ["حي الشرق", "حي الجنوب", "حي الضواحي", "حي المناخ", "حي الزهور", "حي العرب"],
            "دمياط": ["الروضة", "الزرقا", "السرو", "دمياط الجديدة", "راس البر", "عزبة البرج", "فارسكور", "كفر البطيخ", "كفر سعد", "ميت ابوغالب"],
            "سوهاج": ["اخميم", "البلينا", "المراغة", "المنشاه", "جرجا", "جهينة", "دار السلام", "ساقلتة", "سوهاج", "طما", "طهطا"],
            "قنا": ["ابو تشت", "ارمنت", "الوقف", "دشنا", "فرشوط", "قفط", "قنا", "قوص", "نجع حمادي", "نقادة"],
            "كفر_الشيخ": ["البرلـــس", "الحامـول", "الرياض", "بيـــــلا", "دســــوق", "سيدي سالم", "فـــــــــوه", "قليـــــــن", "كفر الشيخ", "مطوبس"],
            "مطروح": ["الحمام", "السلوم", "الضبعة", "العلمين", "النجيلة", "سيدي براني", "سيوة", "مرسي مطروح"]
        }

        self._setup_ui()

    def _setup_ui(self):
        self.frame.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            self.frame, 
            text="تجهيز شيت شركات الشحن (Excel)", 
            font=ctk.CTkFont(size=22, weight="bold")
        ).grid(row=0, column=0, padx=20, pady=(30, 10))

        ctk.CTkLabel(
            self.frame, 
            text="أدخل أرقام الفواتير مفصولة بفاصلة أو مسافة لتوليد ملف Excel تلقائياً",
            font=ctk.CTkFont(size=14)
        ).grid(row=1, column=0, padx=20, pady=5)

        self.ids_entry = ctk.CTkEntry(
            self.frame,
            placeholder_text="مثال: 101, 105, 110",
            width=500,
            height=45,
            justify="right"
        )
        self.ids_entry.grid(row=2, column=0, padx=20, pady=20)

        self.export_btn = ctk.CTkButton(
            self.frame,
            text="🚀 توليد ملف Excel للشحن",
            command=self.start_export_thread,
            height=50,
            font=ctk.CTkFont(size=16, weight="bold"),
            fg_color="#1B5E20",
            hover_color="#2E7D32"
        )
        self.export_btn.grid(row=3, column=0, padx=20, pady=10)

        self.status_label = ctk.CTkLabel(self.frame, text="", font=ctk.CTkFont(size=14))
        self.status_label.grid(row=4, column=0, pady=20)

    def _get_location(self, address):
        """تحليل العنوان لاستخراج المحافظة والمدينة ذكياً"""
        if not address:
            return "", ""
        
        target_gov = ""
        target_city = ""

        # البحث عن المدينة أولاً لأنها أكثر تحديداً
        for gov, cities in self.egypt_mapping.items():
            for city in cities:
                if city in address:
                    target_city = city
                    target_gov = gov
                    return target_gov, target_city
        
        # إذا لم يجد مدينة، يبحث عن المحافظة
        for gov in self.egypt_mapping.keys():
            if gov in address:
                target_gov = gov
                break
        
        return target_gov, target_city

    def start_export_thread(self):
        raw_ids = self.ids_entry.get().strip()
        if not raw_ids:
            messagebox.showwarning("تنبيه", "من فضلك أدخل أرقام الفواتير")
            return
        
        self.export_btn.configure(state="disabled")
        self.status_label.configure(text="جاري معالجة البيانات...", text_color="white")
        threading.Thread(target=self.export_shipping_excel, args=(raw_ids,), daemon=True).start()

    def export_shipping_excel(self, raw_ids):
        try:
            # استخراج الأرقام
            ids = [int(i) for i in re.split(r'[,\s]+', raw_ids) if i.strip().isdigit()]
            if not ids:
                raise ValueError("تنسيق الأرقام غير صحيح")

            # جلب البيانات من الداتابيز
            response = self.supabase.table('invoices').select('*').in_('invoice_id', ids).execute()
            data = response.data

            if not data:
                self.update_status("لم يتم العثور على أي فواتير بهذه الأرقام", "orange")
                return

            rows = []
            for item in data:
                address = item.get('customer_address', '')
                gov, city = self._get_location(address)

                rows.append({
                    "Consignee Name": item.get('customer_name'),
                    "City": gov,
                    "Area": city,
                    "Address": address,
                    "Phone_1": item.get('customer_phone'),
                    "Phone_2": item.get('customer_phone_2', ''),
                    "E-mail": "",
                    "Order ID": item.get('invoice_id'),
                    "Client ID": "",
                    "Item Name": "",
                    "Quantity": "",
                    "Item Description": "",
                    "COD": item.get('final_total', 0),
                    "Weight": "",
                    "Size": "",
                    "Service Type": "Normal COD",
                    "notes": item.get('notes', '')
                })

            # تحويل لـ DataFrame وتصدير Excel
            df = pd.DataFrame(rows)
            # ترتيب الأعمدة حسب طلبك
            columns_order = [
                "Consignee Name", "City", "Area", "Address", "Phone_1", "Phone_2", 
                "E-mail", "Order ID", "Client ID", "Item Name", "Quantity", 
                "Item Description", "COD", "Weight", "Size", "Service Type", "notes"
            ]
            df = df[columns_order]

            filename = f"شحن_طلبات_{datetime.now().strftime('%Y%m%d_%H%M')}.xlsx"
            df.to_excel(filename, index=False)

            self.update_status(f"✅ تم استخراج الملف بنجاح: {filename}", "green")
            os.startfile(filename)

        except Exception as e:
            self.update_status(f"خطأ: {str(e)}", "red")
        finally:
            self.frame.after(0, lambda: self.export_btn.configure(state="normal"))

    def update_status(self, text, color):
        self.frame.after(0, lambda: self.status_label.configure(text=text, text_color=color))