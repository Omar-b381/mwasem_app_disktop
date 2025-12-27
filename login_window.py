import customtkinter as ctk
import tkinter as tk
from tkinter import messagebox
from supabase import Client
import threading
import queue
import time

class LoginDialog(ctk.CTkToplevel):
    """
    نافذة تسجيل دخول احترافية (نسخة محسنة)
    """
    def __init__(self, parent, supabase_client: Client):
        super().__init__(parent)
        self.parent = parent
        self.supabase = supabase_client
        self.user_data = None
        self._is_closing = False

        # إعدادات النافذة
        self.title("تسجيل الدخول")
        self.geometry("420x580") # حجم مناسب ومريح
        self.resizable(False, False)
        
        # جعل النافذة Modal (تمنع التفاعل مع الخلفية)
        self.grab_set()
        self.transient(parent)
        
        # الألوان والخطوط
        self.primary_color = "#1f6aa5" # أزرق احترافي
        self.hover_color = "#144870"
        self.error_color = "#c0392b"
        self.success_color = "#27ae60"
        self.font_title = ctk.CTkFont(family="Cairo", size=24, weight="bold")
        self.font_label = ctk.CTkFont(family="Cairo", size=14)
        self.font_entry = ctk.CTkFont(family="Arial", size=14)

        # مركزية النافذة
        self.center_window()
        
        # قائمة انتظار للنتائج (للتعامل مع الـ Threads)
        self.result_queue = queue.Queue()
        
        # بناء الواجهة
        self.setup_ui()
        
        # بدء فحص قائمة الانتظار
        self.check_queue()
        
        # ربط زر Enter لتسجيل الدخول
        self.bind('<Return>', lambda event: self._attempt_login())
        
        self.wait_window(self)

    def center_window(self):
        """توسيط النافذة بدقة"""
        self.update_idletasks()
        width = self.winfo_width()
        height = self.winfo_height()
        x = (self.winfo_screenwidth() // 2) - (width // 2)
        y = (self.winfo_screenheight() // 2) - (height // 2)
        self.geometry(f'{width}x{height}+{x}+{y}')

    def setup_ui(self):
        """تصميم الواجهة الفنية"""
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(0, weight=1)

        # --- الإطار الرئيسي (الخلفية) ---
        main_frame = ctk.CTkFrame(self, corner_radius=0)
        main_frame.grid(row=0, column=0, sticky="nsew")
        main_frame.grid_columnconfigure(0, weight=1)

        # --- إطار "البطاقة" (Card) في المنتصف ---
        card_frame = ctk.CTkFrame(main_frame, corner_radius=20, fg_color=("white", "#2b2b2b"))
        card_frame.place(relx=0.5, rely=0.5, anchor="center", relwidth=0.85, relheight=0.9)

        # 1. الشعار والعنوان
        ctk.CTkLabel(card_frame, text="🔐", font=ctk.CTkFont(size=48)).pack(pady=(30, 5))
        
        ctk.CTkLabel(card_frame, text="مرحباً بعودتك", font=self.font_title, text_color=self.primary_color).pack(pady=(0, 5))
        
        ctk.CTkLabel(card_frame, text="سجل الدخول لمتابعة أعمالك", font=ctk.CTkFont(family="Cairo", size=12), text_color="gray").pack(pady=(0, 25))

        # 2. حقول الإدخال
        self.username_entry = ctk.CTkEntry(
            card_frame, 
            placeholder_text="👤 اسم المستخدم", 
            height=45, 
            font=self.font_entry,
            justify="right"
        )
        self.username_entry.pack(pady=(0, 15), padx=30, fill="x")

        self.password_entry = ctk.CTkEntry(
            card_frame, 
            placeholder_text="🔒 كلمة المرور", 
            show="•", 
            height=45, 
            font=self.font_entry,
            justify="right"
        )
        self.password_entry.pack(pady=(0, 10), padx=30, fill="x")

        # 3. خيارات إضافية
        check_frame = ctk.CTkFrame(card_frame, fg_color="transparent")
        check_frame.pack(fill="x", padx=35, pady=(0, 20))
        
        self.show_pass_var = ctk.BooleanVar()
        ctk.CTkCheckBox(
            check_frame, 
            text="إظهار الرمز", 
            variable=self.show_pass_var, 
            command=self.toggle_password,
            font=ctk.CTkFont(family="Cairo", size=12),
            checkbox_width=18, checkbox_height=18,
            text_color="gray"
        ).pack(side="right")

        # 4. زر الدخول (Call to Action)
        self.login_button = ctk.CTkButton(
            card_frame, 
            text="تسجيل الدخول", 
            command=self._attempt_login,
            height=50,
            font=ctk.CTkFont(family="Cairo", size=16, weight="bold"),
            fg_color=self.primary_color,
            hover_color=self.hover_color,
            corner_radius=10
        )
        self.login_button.pack(pady=(10, 20), padx=30, fill="x")

        # 5. منطقة الرسائل (Status)
        self.status_label = ctk.CTkLabel(
            card_frame, 
            text="", 
            font=ctk.CTkFont(family="Cairo", size=12),
            wraplength=250
        )
        self.status_label.pack(pady=(0, 20))

        # التركيز المبدئي
        self.username_entry.focus()

    def toggle_password(self):
        """تبديل رؤية كلمة المرور"""
        if self.show_pass_var.get():
            self.password_entry.configure(show="")
        else:
            self.password_entry.configure(show="•")

    def _attempt_login(self):
        """بدء عملية التسجيل"""
        username = self.username_entry.get().strip()
        password = self.password_entry.get().strip()

        if not username or not password:
            self.show_status("⚠️ يرجى ملء جميع الحقول", "error")
            self._shake_window()
            return

        # تغيير حالة الواجهة
        self.set_loading_state(True)
        
        # تشغيل في الخلفية
        threading.Thread(target=self._perform_login_task, args=(username, password), daemon=True).start()

    def _perform_login_task(self, username, password):
        """الاتصال بـ Supabase في خيط منفصل"""
        try:
            # محاكاة تأخير بسيط لجمالية الواجهة (اختياري)
            # time.sleep(0.5) 
            
            # استدعاء دالة قاعدة البيانات
            response = self.supabase.rpc('check_user_credentials', {
                'username_input': username,
                'password_input': password
            }).execute()

            self.result_queue.put(('success', response, username))

        except Exception as e:
            self.result_queue.put(('error', str(e)))

    def check_queue(self):
        """مراقبة النتائج القادمة من الخيط المنفصل"""
        try:
            while True:
                msg_type, *data = self.result_queue.get_nowait()
                
                if msg_type == 'success':
                    self._handle_success(data[0], data[1])
                elif msg_type == 'error':
                    self._handle_error(data[0])
                    
        except queue.Empty:
            pass
        
        if not self._is_closing:
            self.after(100, self.check_queue)

    def _handle_success(self, response, username):
        """عند نجاح الاتصال"""
        if response.data:
            # العثور على المستخدم
            user_data_raw = response.data if isinstance(response.data, list) else [response.data]
            if len(user_data_raw) > 0:
                self.user_data = user_data_raw[0]
                self.show_status(f"✅ تم الدخول بنجاح، مرحباً {username}", "success")
                self.after(800, self.destroy) # إغلاق بعد لحظة قصيرة لرؤية رسالة النجاح
            else:
                self._handle_fail()
        else:
            self._handle_fail()

    def _handle_fail(self):
        """بيانات خاطئة"""
        self.set_loading_state(False)
        self.show_status("❌ اسم المستخدم أو كلمة المرور غير صحيحة", "error")
        self.password_entry.delete(0, 'end')
        self._shake_window()

    def _handle_error(self, error_msg):
        """خطأ في الاتصال"""
        self.set_loading_state(False)
        print(f"Login Error: {error_msg}")
        self.show_status("🚫 خطأ في الاتصال بالخادم. تحقق من الإنترنت.", "error")

    def show_status(self, message, type="info"):
        """عرض الرسائل بألوان مختلفة"""
        color = "gray"
        if type == "error": color = self.error_color
        elif type == "success": color = self.success_color
        
        self.status_label.configure(text=message, text_color=color)

    def set_loading_state(self, is_loading):
        """تغيير شكل الواجهة أثناء التحميل"""
        if is_loading:
            self.username_entry.configure(state="disabled")
            self.password_entry.configure(state="disabled")
            self.login_button.configure(state="disabled", text="جاري التحقق... ⏳")
            self.show_status("جاري الاتصال بقاعدة البيانات...", "info")
        else:
            self.username_entry.configure(state="normal")
            self.password_entry.configure(state="normal")
            self.login_button.configure(state="normal", text="تسجيل الدخول")

    def _shake_window(self):
        """تأثير اهتزاز بسيط عند الخطأ (اختياري)"""
        x = self.winfo_x()
        y = self.winfo_y()
        for i in range(0, 4):
            self.geometry(f"{self.winfo_width()}x{self.winfo_height()}+{x+5}+{y}")
            self.update()
            time.sleep(0.02)
            self.geometry(f"{self.winfo_width()}x{self.winfo_height()}+{x-5}+{y}")
            self.update()
            time.sleep(0.02)
        self.geometry(f"{self.winfo_width()}x{self.winfo_height()}+{x}+{y}")

    def destroy(self):
        self._is_closing = True
        super().destroy()

def show_login_window(root, supabase_client: Client):
    """نقطة الدخول لاستدعاء النافذة"""
    # يمكنك تغيير الثيم هنا ليتناسب مع ذوقك
    ctk.set_appearance_mode("System") 
    ctk.set_default_color_theme("blue") 
    
    dialog = LoginDialog(root, supabase_client)
    return dialog.user_data