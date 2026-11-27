from django.urls import path
from .views import generate_custom_difficulty_challenge, init_pow, protected_endpoint

urlpatterns = [
    path("init/", init_pow, name="init-pow"),
    path("protected/", protected_endpoint, name="protected-endpoint"),
    path("custom-difficulty-challenge/", generate_custom_difficulty_challenge, name="custom-difficulty-challenge"),
]
