from django import forms

from .models import Category, Product


class CategoryForm(forms.ModelForm):
    class Meta:
        model = Category
        fields = ["name", "slug", "sort_order", "is_active"]
        labels = {
            "name": "نام دسته",
            "slug": "اسلاگ",
            "sort_order": "ترتیب نمایش",
            "is_active": "فعال",
        }
        widgets = {
            "name": forms.TextInput(attrs={"class": "form-control", "placeholder": "مثلاً انگشتر"}),
            "slug": forms.TextInput(attrs={"class": "form-control", "placeholder": "مثلاً ring"}),
            "sort_order": forms.NumberInput(attrs={"class": "form-control", "min": 0}),
        }


class ProductForm(forms.ModelForm):
    class Meta:
        model = Product
        fields = [
            "category",
            "name",
            "detail",
            "image",
            "karat",
            "weight",
            "code",
            "wage",
            "is_active",
        ]
        labels = {
            "category": "دسته",
            "name": "نام محصول",
            "detail": "توضیح کوتاه",
            "image": "عکس",
            "karat": "عیار",
            "weight": "وزن (گرم)",
            "code": "کد محصول",
            "wage": "اجرت (تومان)",
            "is_active": "فعال / قابل نمایش",
        }
        widgets = {
            "category": forms.Select(attrs={"class": "form-control"}),
            "name": forms.TextInput(attrs={"class": "form-control"}),
            "detail": forms.TextInput(attrs={"class": "form-control"}),
            "image": forms.ClearableFileInput(attrs={"class": "form-control"}),
            "karat": forms.NumberInput(attrs={"class": "form-control", "min": 1}),
            "weight": forms.NumberInput(attrs={"class": "form-control", "step": "0.001", "min": "0"}),
            "code": forms.TextInput(attrs={"class": "form-control"}),
            "wage": forms.NumberInput(attrs={"class": "form-control", "min": 0}),
        }
