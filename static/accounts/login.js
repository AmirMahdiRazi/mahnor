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
    const biometricButton = document.getElementById("biometric-button");
    const biometricNote = document.getElementById("biometric-note");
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

        // Show / hide forms with smooth transition
        if (isLogin) {
            registerForm.hidden = true;
            registerForm.classList.remove("is-active");
            loginForm.hidden = false;
            // Force reflow for transition
            void loginForm.offsetWidth;
            loginForm.classList.add("is-active");
        } else {
            loginForm.hidden = true;
            loginForm.classList.remove("is-active");
            registerForm.hidden = false;
            void registerForm.offsetWidth;
            registerForm.classList.add("is-active");
        }

        // Update card heading
        if (cardTitle) cardTitle.textContent = content[mode].title;
        if (cardDescription) cardDescription.textContent = content[mode].description;
        if (cardWelcome) cardWelcome.textContent = content[mode].welcome;

        // Update header active state
        modeLinks.forEach(link => {
            const linkMode = link.getAttribute("data-mode");
            link.classList.toggle("active", linkMode === mode);
        });

        // Slight card height adjustment class
        if (accountCard) {
            accountCard.classList.toggle("is-register", !isLogin);
        }

        // Accessibility: focus first input of the active form
        const firstInput = (isLogin ? loginForm : registerForm).querySelector("input:not([type=hidden])");
        if (firstInput) {
            setTimeout(() => firstInput.focus(), 180);
        }
    }

    // Header links (ثبت‌نام / ورود)
    modeLinks.forEach(link => {
        link.addEventListener("click", (e) => {
            e.preventDefault();
            const mode = link.getAttribute("data-mode");
            setMode(mode);
        });
    });

    // In-form switch links
    modeSwitches.forEach(link => {
        link.addEventListener("click", (e) => {
            e.preventDefault();
            const mode = link.getAttribute("data-mode");
            setMode(mode);
        });
    });

    // Prevent the whole header-account anchor from navigating
    const headerAccount = document.querySelector(".header-account");
    if (headerAccount) {
        headerAccount.addEventListener("click", (e) => {
            // Only prevent if the click was on a mode-link (already handled)
            if (e.target.closest(".mode-link")) {
                e.preventDefault();
            }
        });
    }

    // Password visibility toggles (works for all forms)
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

    // Mobile menu
    if (mobileMenuButton && mainNav) {
        mobileMenuButton.addEventListener("click", () => {
            const isOpen = mainNav.classList.toggle("open");
            mobileMenuButton.setAttribute("aria-expanded", String(isOpen));
            mobileMenuButton.setAttribute("aria-label", isOpen ? "بستن منو" : "باز کردن منو");
        });
        mainNav.querySelectorAll("a").forEach(link => {
            link.addEventListener("click", () => {
                mainNav.classList.remove("open");
                mobileMenuButton.setAttribute("aria-expanded", "false");
            });
        });
    }

    // Mobile number formatting (both forms)
    document.querySelectorAll('input[name="mobile"]').forEach(input => {
        input.addEventListener("input", () => {
            input.value = input.value.replace(/[^0-9]/g, "").slice(0, 11);
        });
    });

    // Biometric (display only)
    if (biometricButton && biometricNote) {
        biometricButton.addEventListener("click", () => {
            biometricNote.textContent = "ورود با اثر انگشت هنوز فعال نشده است.";
        });
    }

    // Prevent double submit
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

    // Auto-switch to register mode if the page was re-rendered with register field errors
    const hasRegisterErrors =
        document.getElementById("first-name-error") ||
        document.getElementById("last-name-error") ||
        document.getElementById("password1-error") ||
        document.getElementById("password2-error");

    if (hasRegisterErrors) {
        setMode("register");
    } else {
        // Ensure login is the default visible state
        setMode("login");
    }
});
