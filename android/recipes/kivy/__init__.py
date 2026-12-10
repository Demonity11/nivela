"""Receita do Kivy sem o pacote ``requests``.

O python-for-android atual resolve as dependências Python do Kivy (requests → charset-normalizer)
e escolhe um wheel "android" do charset-normalizer que o pip do próprio build depois recusa
("is not a supported wheel on this platform"). O Nivela não usa ``requests`` (usa urllib),
então tiramos essa dependência.
"""
import os

import pythonforandroid.recipes.kivy as original
from pythonforandroid.recipes.kivy import KivyRecipe


class KivyNivelaRecipe(KivyRecipe):
    python_depends = ["certifi", "filetype"]

    def get_recipe_dir(self):
        # os patches (use_cython.patch etc.) ficam na pasta da receita original
        return os.path.dirname(original.__file__)


recipe = KivyNivelaRecipe()
