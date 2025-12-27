import customtkinter as ctk
from tkinter import messagebox
from supabase import create_client, Client
import sys
import os

# استيراد التابات (تأكد أن هذه الملفات موجودة في نفس المجلد)
try:
    from login_window import show_login_window
    from invoice_tab import InvoiceTab
    from export_tab import ExportTab
    from edit_tab import EditInvoiceTab
    from tracking_tab import TrackingTab
    from po_tab import POInvoiceTab
    from inventory_tab import InventoryTab
    from crm_tab import CRMTab
    from expenses_tab import ExpensesTab
    from partners_tab import PartnersTab
    from shipping_tab import ShippingTab
except ImportError as e:
    print(f"❌ Error importing tabs: {e}")
    # لا نوقف البرنامج هنا لنسمح للمستخدم بمعرفة الملف الناقص عند التشغيل

# إعدادات Supabase
SUPABASE_URL = "https://dtklpugpwejrjnkxdkhh.supabase.co"
SUPABASE_KEY = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6ImR0a2xwdWdwd2Vqcmpua3hka2hoIiwicm9sZSI6ImFub24iLCJpYXQiOjE3NjIwOTg0OTEsImV4cCI6MjA3NzY3NDQ5MX0.ZUPzyPWPzZBabr3HjBtg08Fccm6Kq_hRd-9V8muk57Y"

class App(ctk.CTk):
    def __init__(self, user_role="none"):
        super().__init__()
        
        self.user_role = user_role
        self.should_relogin = False  

        # الاتصال بـ Supabase
        try:
            self.supabase: Client = create_client(SUPABASE_URL, SUPABASE_KEY)
            print("✅ Connected to Supabase")
        except Exception as e:
            messagebox.showerror("خطأ اتصال", f"لا يمكن الاتصال بقاعدة البيانات:\n{str(e)}")
            sys.exit(1)

        # إعدادات النافذة
        self.title(f"نظام إدارة مواسم - ({self.user_role.upper()})")
        self.geometry("1280x900")
        ctk.set_appearance_mode("Dark")
        
        # زر تسجيل الخروج
        self.logout_btn = ctk.CTkButton(
            self, 
            text="🚪 تسجيل خروج", 
            command=self.logout, 
            width=100, 
            height=30, 
            fg_color="#c0392b", 
            hover_color="#922b21",
            font=("Arial", 12, "bold")
        )
        self.logout_btn.place(relx=0.01, rely=0.01, anchor="nw")

        self.create_tabs()

    def create_tabs(self):
        """إنشاء التبويبات بناءً على الصلاحيات"""
        # استخدام self.tab_view وتوحيد الاسم في كل الكود
        self.tab_view = ctk.CTkTabview(self, width=1180, height=860)
        self.tab_view.pack(padx=10, pady=(40, 10), fill="both", expand=True)

        # --- (1) تابات الـ ADMIN ---
        if self.user_role == "admin":
            self.tab_invoice = self.tab_view.add("🧾 فاتورة جديدة")
            self.invoice_manager = InvoiceTab(self.tab_invoice, self.supabase, self.user_role)

            self.tab_edit = self.tab_view.add("✏️ تعديل الفواتير")
            self.edit_manager = EditInvoiceTab(self.tab_edit, self.supabase)

            self.tab_export = self.tab_view.add("🖨️ طباعة وتصدير")
            self.export_manager = ExportTab(self.tab_export, self.supabase, self)

            self.tab_tracking = self.tab_view.add("🚚 متابعة الأوردرات")
            self.tracking_manager = TrackingTab(self.tab_tracking, self.supabase)
            
            # تصحيح الخطأ هنا: تم استخدام self.tab_view بدلاً من self.tabview
            self.tab_shipping = self.tab_view.add("الشحن")
            self.shipping_manager = ShippingTab(self.tab_shipping, self.supabase)
            
            self.tab_view.set("🧾 فاتورة جديدة")

        # --- (2) تابات الـ OWNER ---
        elif self.user_role == "owner":
            self.tab_inventory = self.tab_view.add("📦 إدارة المخزون")
            self.inventory_manager = InventoryTab(self.tab_inventory, self.supabase)
            
            self.tab_crm = self.tab_view.add("👥 العملاء (CRM)")
            self.crm_manager = CRMTab(self.tab_crm, self.supabase)

            self.tab_expenses = self.tab_view.add("💸 مصروفات ورواتب")
            self.expenses_manager = ExpensesTab(self.tab_expenses, self.supabase)

            self.tab_partners = self.tab_view.add("🤝 أنصبة الشركاء")
            self.partners_manager = PartnersTab(self.tab_partners, self.supabase)

            self.tab_po = self.tab_view.add("📋 أوامر التوريد")
            self.po_manager = POInvoiceTab(self.tab_po)
            
            self.tab_view.set("📦 إدارة المخزون")

        else:
            lbl = ctk.CTkLabel(self, text="ليس لديك صلاحية للوصول لأي تبويب.", font=("Arial", 20))
            lbl.pack(expand=True)

    def logout(self):
        """دالة تسجيل الخروج"""
        if messagebox.askyesno("تسجيل خروج", "هل تريد تسجيل الخروج والعودة للقائمة الرئيسية؟"):
            self.should_relogin = True
            self.destroy()

# ========================================================
# المنطق الرئيسي للتشغيل
# ========================================================
if __name__ == "__main__":
    while True:
        # إنشاء نافذة مؤقتة فقط لتشغيل Login Window
        login_root = ctk.CTk()
        login_root.withdraw() # إخفاء النافذة الرئيسية لـ customtkinter
        
        user_data = None
        try:
            # إنشاء اتصال للتحقق
            client = create_client(SUPABASE_URL, SUPABASE_KEY)
            user_data = show_login_window(login_root, client)
        except Exception as e:
            messagebox.showerror("خطأ", f"فشل بدء نظام الدخول: {e}")
            break
        finally:
            # تدمير نافذة الدخول تماماً قبل تشغيل التطبيق الأساسي
            if login_root.winfo_exists():
                login_root.destroy()

        # التحقق من نجاح تسجيل الدخول
        if user_data:
            role = (
                user_data.get('role') or 
                user_data.get('user_role') or 
                'none'
            )
            
            # تشغيل التطبيق الرئيسي
            app = App(user_role=role)
            app.mainloop() 
            
            # التحقق هل العميل ضغط logout أم أغلق البرنامج
            if not app.should_relogin:
                print("إغلاق نهائي للبرنامج.")
                break
            else:
                print("إعادة توجيه لصفحة الدخول...")
                continue
        else:
            # إذا أغلق المستخدم نافذة الدخول
            print("تم إنهاء البرنامج.")
            break