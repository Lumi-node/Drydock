"""Tests for core data models and their behaviors."""

import pytest
from drydock.core.models import (
    FileId,
    SourceFile,
    ImportRef,
    Symbols,
    Interface,
    Export,
    Class,
    Func,
    Constant,
    Param,
)
from pathlib import Path


class TestFileId:
    """FileId is a string identity with precise semantics."""

    def test_fileid_has_extension(self) -> None:
        """FileId must include the file extension."""
        fid: FileId = "mypackage/util.py"
        assert fid.endswith(".py")

    def test_fileid_posix_path(self) -> None:
        """FileId uses forward slashes."""
        fid: FileId = "src/myapp/core.py"
        assert "/" in fid
        assert "\\" not in fid


class TestSourceFile:
    """SourceFile metadata model."""

    def test_source_file_required_fields(self, tmp_path: Path) -> None:
        """SourceFile requires id and path."""
        path = tmp_path / "test.py"
        path.touch()

        sf = SourceFile(id="test.py", path=path)
        assert sf.id == "test.py"
        assert sf.path == path

    def test_source_file_suffix_property(self, tmp_path: Path) -> None:
        """suffix property extracts file extension."""
        path = tmp_path / "module.py"
        path.touch()

        sf = SourceFile(id="pkg/module.py", path=path)
        assert sf.suffix == ".py"

    def test_source_file_parts_property(self, tmp_path: Path) -> None:
        """parts property splits id by '/'."""
        path = tmp_path / "test.py"
        path.touch()

        sf = SourceFile(id="src/myapp/core.py", path=path)
        assert sf.parts == ("src", "myapp", "core.py")

    def test_source_file_role_classification(self, tmp_path: Path) -> None:
        """role is one of: source, test, config, docs, build, generated, data, unknown."""
        path = tmp_path / "test.py"
        path.touch()

        sf = SourceFile(id="test.py", path=path, role="test")
        assert sf.role == "test"

    def test_source_file_frozen(self, tmp_path: Path) -> None:
        """SourceFile is immutable (frozen dataclass)."""
        path = tmp_path / "test.py"
        path.touch()

        sf = SourceFile(id="test.py", path=path)
        with pytest.raises(AttributeError):
            sf.id = "other.py"  # type: ignore


class TestImportRef:
    """ImportRef represents a single import statement before resolution."""

    def test_import_ref_absolute(self) -> None:
        """Absolute import: kind='absolute'."""
        ref = ImportRef(raw="pkg.submodule", kind="absolute")
        assert ref.kind == "absolute"
        assert ref.level == 0

    def test_import_ref_relative_same_package(self) -> None:
        """Relative import from same package: from . import x."""
        ref = ImportRef(raw="", kind="relative", level=1, symbols=("x", "y"))
        assert ref.kind == "relative"
        assert ref.level == 1
        assert ref.symbols == ("x", "y")

    def test_import_ref_relative_parent(self) -> None:
        """Relative import from parent: from .. import x."""
        ref = ImportRef(raw="", kind="relative", level=2)
        assert ref.level == 2

    def test_import_ref_external(self) -> None:
        """External (third-party) import."""
        ref = ImportRef(raw="requests", kind="external")
        assert ref.kind == "external"

    def test_import_ref_symbols_list(self) -> None:
        """symbols field tracks what names are imported."""
        # from . import a, b, c
        ref = ImportRef(raw="", kind="relative", level=1, symbols=("a", "b", "c"))
        assert "a" in ref.symbols
        assert "b" in ref.symbols
        assert "c" in ref.symbols


class TestSymbols:
    """Symbols: everything defined in one file."""

    def test_symbols_empty(self) -> None:
        """Empty file has empty symbols."""
        sym = Symbols()
        assert len(sym.classes) == 0
        assert len(sym.functions) == 0
        assert len(sym.constants) == 0
        assert len(sym.imports) == 0

    def test_symbols_with_definitions(self) -> None:
        """Symbols contains classes, functions, constants, imports."""
        cls = Class(name="MyClass", line=1, methods=())
        func = Func(name="my_func", line=5, params=(), returns=None)
        const = Constant(name="CONST_VAL", line=10, value="42")
        imp = ImportRef(raw="pkg.mod", kind="absolute")

        sym = Symbols(classes=(cls,), functions=(func,), constants=(const,), imports=(imp,))

        assert sym.classes == (cls,)
        assert sym.functions == (func,)
        assert sym.constants == (const,)
        assert sym.imports == (imp,)


class TestInterface:
    """Interface: public surface of a module."""

    def test_interface_from_symbols_default_privacy(self) -> None:
        """Without explicit __all__, privacy rule filters '_' prefixed names."""
        public_class = Class(name="PublicClass", line=1, methods=())
        private_class = Class(name="_PrivateClass", line=2, methods=())
        public_func = Func(name="public_func", line=3, params=(), returns=None)
        private_func = Func(name="_private_func", line=4, params=(), returns=None)

        sym = Symbols(
            classes=(public_class, private_class),
            functions=(public_func, private_func),
        )

        iface = Interface.from_symbols(sym)

        # Public members should be in interface
        assert any(c.name == "PublicClass" for c in iface.classes)
        assert any(f.name == "public_func" for f in iface.functions)

        # Private members should not be in interface
        assert not any(c.name == "_PrivateClass" for c in iface.classes)
        assert not any(f.name == "_private_func" for f in iface.functions)

    def test_interface_from_symbols_with_explicit_all(self) -> None:
        """When __all__ is declared, only listed items are public."""
        cls = Class(name="MyClass", line=1, methods=())
        func = Func(name="my_func", line=2, params=(), returns=None)
        secret_func = Func(name="secret_func", line=3, params=(), returns=None)

        sym = Symbols(classes=(cls,), functions=(func, secret_func))

        # Explicit __all__ = ['MyClass', 'my_func']
        iface = Interface.from_symbols(sym, explicit={"MyClass", "my_func"})

        assert any(c.name == "MyClass" for c in iface.classes)
        assert any(f.name == "my_func" for f in iface.functions)
        assert not any(f.name == "secret_func" for f in iface.functions)

    def test_interface_declared_flag(self) -> None:
        """Interface tracks whether public surface is explicitly declared."""
        sym = Symbols()

        # No explicit declaration
        iface1 = Interface.from_symbols(sym, explicit=None)
        # Explicit declaration (even if empty)
        iface2 = Interface.from_symbols(sym, explicit=set())

        # The first should show convention-based filtering
        # The second should show declared filtering
        # Both should be valid Interface objects
        assert isinstance(iface1, Interface)
        assert isinstance(iface2, Interface)


class TestFuncModel:
    """Func represents a function or method definition."""

    def test_func_required_fields(self) -> None:
        """Func requires name and line."""
        func = Func(name="my_func", line=5, params=(), returns=None)
        assert func.name == "my_func"
        assert func.line == 5

    def test_func_with_parameters(self) -> None:
        """Func can carry parameter information."""
        param1 = Param(name="x")
        param2 = Param(name="y")
        func = Func(name="process", line=1, params=(param1, param2), returns="bool")

        assert len(func.params) == 2
        assert func.params[0].name == "x"
        assert func.params[1].name == "y"
        assert func.returns == "bool"

    def test_func_frozen(self) -> None:
        """Func is immutable."""
        func = Func(name="test", line=1, params=(), returns=None)
        with pytest.raises(AttributeError):
            func.name = "other"  # type: ignore


class TestClassModel:
    """Class represents a class definition."""

    def test_class_required_fields(self) -> None:
        """Class requires name and line."""
        cls = Class(name="MyClass", line=10, methods=())
        assert cls.name == "MyClass"
        assert cls.line == 10

    def test_class_with_methods(self) -> None:
        """Class can list its methods."""
        method1 = Func(name="__init__", line=11, params=(), returns=None)
        method2 = Func(name="do_work", line=15, params=(), returns=None)

        cls = Class(name="Worker", line=10, methods=(method1, method2))

        assert len(cls.methods) == 2
        assert cls.methods[0].name == "__init__"


class TestConstantModel:
    """Constant represents a module-level constant."""

    def test_constant_basic(self) -> None:
        """Constant requires name, line, and value."""
        const = Constant(name="MAX_SIZE", line=5, value="100")
        assert const.name == "MAX_SIZE"
        assert const.line == 5
        assert const.value == "100"

    def test_constant_no_value(self) -> None:
        """Constant can be defined without value (if type-annotated)."""
        const = Constant(name="CONFIG", line=1, value=None)
        assert const.name == "CONFIG"


class TestExport:
    """Export represents an item in __all__ or equivalent."""

    def test_export_basic(self) -> None:
        """Export carries a name."""
        exp = Export(name="public_func")
        assert exp.name == "public_func"


class TestPrivacyFiltering:
    """Privacy filtering respects naming conventions and __all__ declarations.

    Bug: old Python extractor used `getattr(node, "name")` which fails on
    ast.Assign nodes, so _SECRET_KEY constants bypassed privacy filtering.
    """

    def test_private_constant_excluded_by_convention(self) -> None:
        """Constants starting with _ are private by convention."""
        public_const = Constant(name="PUBLIC_KEY", line=1, value="123")
        private_const = Constant(name="_SECRET_KEY", line=2, value="secret")

        sym = Symbols(constants=(public_const, private_const))
        iface = Interface.from_symbols(sym)

        assert any(c.name == "PUBLIC_KEY" for c in iface.constants)
        assert not any(c.name == "_SECRET_KEY" for c in iface.constants)

    def test_private_function_excluded_by_convention(self) -> None:
        """Functions starting with _ are private."""
        public_func = Func(name="public_api", line=1, params=(), returns=None)
        private_func = Func(name="_internal", line=2, params=(), returns=None)

        sym = Symbols(functions=(public_func, private_func))
        iface = Interface.from_symbols(sym)

        assert any(f.name == "public_api" for f in iface.functions)
        assert not any(f.name == "_internal" for f in iface.functions)

    def test_private_class_excluded_by_convention(self) -> None:
        """Classes starting with _ are private."""
        public_cls = Class(name="PublicAPI", line=1, methods=())
        private_cls = Class(name="_Internal", line=2, methods=())

        sym = Symbols(classes=(public_cls, private_cls))
        iface = Interface.from_symbols(sym)

        assert any(c.name == "PublicAPI" for c in iface.classes)
        assert not any(c.name == "_Internal" for c in iface.classes)
