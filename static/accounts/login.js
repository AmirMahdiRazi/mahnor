document.addEventListener("DOMContentLoaded", () => {
    const loginForm = document.getElementById("login-form");
    const registerForm = document.getElementById("register-form");
    const cardTitle = document.getElementById("card-title");
    const cardDescription = document.getElementById("card-description");
    const cardWelcome = document.getElementById("card-welcome");
    const modeLinks = document.querySelectorAll(".mode-link");
    const modeSwitches = document.querySelectorAll(".mode-switch");
    const mobileMenuButton = document.querySelector(".mobile-menu");
    const mainNav = document.querySelector(".main-nav");
    const accountCard = document.getElementById("account-card");

    const content = {
        login: {
            title: "ورود به حساب کاربری",
            description: "برای ادامه، شماره موبایل و رمز عبور خود را وارد کنید.",
            welcome: "به زرین گالری خوش آمدید"
        },
        register: {
            title: "ایجاد حساب کاربری",
            description: "برای ثبت‌نام، اطلاعات زیر را وارد کنید.",
            welcome: "به خانواده زرین گالری بپیوندید"
        }
    };

    function setMode(mode) {
        if (mode !== "login" && mode !== "register") return;

        const isLogin = mode === "login";

        if (isLogin) {
            registerForm.hidden = true;
            registerForm.classList.remove("is-active");
            loginForm.hidden = false;
            void loginForm.offsetWidth;
            loginForm.classList.add("is-active");
        } else {
            loginForm.hidden = true;
            loginForm.classList.remove("is-active");
            registerForm.hidden = false;
            void registerForm.offsetWidth;
            registerForm.classList.add("is-active");
        }

        if (cardTitle) cardTitle.textContent = content[mode].title;
        if (cardDescription) cardDescription.textContent = content[mode].description;
        if (cardWelcome) cardWelcome.textContent = content[mode].welcome;

        modeLinks.forEach(link => {
            const linkMode = link.getAttribute("data-mode");
            link.classList.toggle("active", linkMode === mode);
        });

        if (accountCard) {
            accountCard.classList.toggle("is-register", !isLogin);
        }
    }

    modeLinks.forEach(link => {
        link.addEventListener("click", (e) => {
            e.preventDefault();
            setMode(link.getAttribute("data-mode"));
        });
    });

    modeSwitches.forEach(link => {
        link.addEventListener("click", (e) => {
            e.preventDefault();
            setMode(link.getAttribute("data-mode"));
        });
    });

    const headerAccount = document.querySelector(".header-account");
    if (headerAccount) {
        headerAccount.addEventListener("click", (e) => {
            if (e.target.closest(".mode-link")) e.preventDefault();
        });
    }

    document.querySelectorAll(".toggle-password").forEach(btn => {
        btn.addEventListener("click", () => {
            const targetId = btn.getAttribute("data-target");
            const input = document.getElementById(targetId);
            if (!input) return;
            const willShow = input.type === "password";
            input.type = willShow ? "text" : "password";
            btn.classList.toggle("is-visible", willShow);
            btn.setAttribute("aria-pressed", String(willShow));
            btn.setAttribute("aria-label", willShow ? "مخفی‌کردن رمز عبور" : "نمایش رمز عبور");
        });
    });

    if (mobileMenuButton && mainNav) {
        mobileMenuButton.addEventListener("click", () => {
            const isOpen = mainNav.classList.toggle("open");
            mobileMenuButton.setAttribute("aria-expanded", String(isOpen));
        });
    }

    document.querySelectorAll('input[name="mobile"]').forEach(input => {
        input.addEventListener("input", () => {
            input.value = input.value.replace(/[^0-9۰-۹]/g, "").slice(0, 11);
        });
    });

    // --- تاریخ تولد شمسی: سال / ماه / روز ---
    const by = document.getElementById("id_birth_year");
    const bm = document.getElementById("id_birth_month");
    const bd = document.getElementById("id_birth_day");

    function jalaliLeap(jy) {
        // سال‌های کبیسه رایج تقویم جلالی
        const breaks = [1, 5, 9, 13, 17, 22, 26, 30];
        return breaks.includes(jy % 33);
    }

    function maxDay(jy, jm) {
        if (jm >= 1 && jm <= 6) return 31;
        if (jm >= 7 && jm <= 11) return 30;
        if (jm === 12) return jalaliLeap(jy) ? 30 : 29;
        return 31;
    }

    function clampBirthDay() {
        if (!by || !bm || !bd) return;
        const y = parseInt(by.value, 10) || 0;
        const m = parseInt(bm.value, 10) || 0;
        let d = parseInt(bd.value, 10) || 0;
        if (m < 1 || m > 12) return;
        const max = maxDay(y || 1400, m);
        bd.setAttribute("max", String(max));
        if (d > max) {
            bd.value = String(max);
        }
    }

    [by, bm, bd].forEach(el => {
        if (!el) return;
        el.addEventListener("input", () => {
            el.value = el.value.replace(/[^0-9۰-۹]/g, "");
            if (el === by) el.value = el.value.slice(0, 4);
            if (el === bm || el === bd) el.value = el.value.slice(0, 2);
            clampBirthDay();
        });
        el.addEventListener("change", clampBirthDay);
    });

    [loginForm, registerForm].forEach(form => {
        if (!form) return;
        form.addEventListener("submit", () => {
            const submitButton = form.querySelector(".submit-button");
            if (submitButton && form.checkValidity()) {
                submitButton.classList.add("is-submitting");
                submitButton.setAttribute("aria-busy", "true");
                const label = form.dataset.mode === "register" ? "در حال ثبت‌نام..." : "در حال ورود...";
                const span = submitButton.querySelector("span");
                if (span) span.textContent = label;
            }
        });
    });

    // حالت اولیه از سرور (بعد از خطای ثبت‌نام روی همان فرم می‌ماند)
    const initialMode =
        (document.body && document.body.dataset.authMode) ||
        (accountCard && accountCard.dataset.authMode) ||
        "login";
    setMode(initialMode === "register" ? "register" : "login");
});
