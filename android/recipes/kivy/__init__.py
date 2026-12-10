"""Receita do Kivy sem o pacote ``requests``.

O python-for-android atual resolve as dependências Python do Kivy (requests → charset-normalizer)
e escolhe um wheel "android" do charset-normalizer que o pip do próprio build depois recusa
("is not a supported wheel on this platform"). O Nivela não usa ``requests`` (usa urllib),
então tiramos essa dependência.
"""
from pythonforandroid.recipes.kivy import KivyRecipe


class KivyNivelaRecipe(KivyRecipe):
    python_depends = ["certifi", "filetype"]


recipe = KivyNivelaRecipe()
