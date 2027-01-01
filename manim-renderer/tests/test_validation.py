import unittest

from app import validate_code


SAFE_SCENE = '''from manim import *


class LessonScene(Scene):
    def construct(self):
        title = Text("Les fractions")
        self.play(Write(title))
        self.wait(1)
'''


class ManimCodeValidationTests(unittest.TestCase):
    def test_accepts_simple_pedagogical_scene(self):
        validate_code(SAFE_SCENE, "LessonScene")

    def test_rejects_os_import(self):
        code = '''import os
from manim import *
class LessonScene(Scene):
    def construct(self):
        self.wait(1)
'''
        with self.assertRaises(ValueError):
            validate_code(code, "LessonScene")

    def test_rejects_private_attribute_access(self):
        code = '''from manim import *
class LessonScene(Scene):
    def construct(self):
        value = self.__class__
'''
        with self.assertRaises(ValueError):
            validate_code(code, "LessonScene")

    def test_rejects_dynamic_code_execution(self):
        code = '''from manim import *
class LessonScene(Scene):
    def construct(self):
        exec("print(1)")
'''
        with self.assertRaises(ValueError):
            validate_code(code, "LessonScene")

    def test_requires_requested_scene_name(self):
        with self.assertRaises(ValueError):
            validate_code(SAFE_SCENE, "OtherScene")

    def test_rejects_non_scene_class(self):
        code = '''from manim import *
class LessonScene:
    def construct(self):
        self.wait(1)
'''
        with self.assertRaises(ValueError):
            validate_code(code, "LessonScene")

    def test_rejects_multiple_scene_classes(self):
        code = '''from manim import *
class LessonScene(Scene):
    def construct(self):
        self.wait(1)
class OtherScene(Scene):
    def construct(self):
        self.wait(1)
'''
        with self.assertRaises(ValueError):
            validate_code(code, "LessonScene")


if __name__ == "__main__":
    unittest.main()
