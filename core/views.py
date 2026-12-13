from django.shortcuts import redirect


def home(request):
    if request.user.is_authenticated:
        return redirect("characters:detail")
    return redirect("accounts:login")
