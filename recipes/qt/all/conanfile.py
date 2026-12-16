import os

from conan import ConanFile
from conan.tools.build import cross_building
from conan.tools.cmake import CMake, CMakeConfigDeps, CMakeToolchain, cmake_layout
from conan.tools.files import apply_conandata_patches, copy, export_conandata_patches
from conan.tools.scm import Git

required_conan_version = ">=2.20"


class QtRecipe(ConanFile):
    name = "qt"
    package_type = "library"
    implements = ["auto_shared_fpic"]
    settings = "os", "arch", "compiler", "build_type"
    no_copy_source = True

    options = {
        "shared": [True, False],
        "fPIC": [True, False],
        "gui": [True, False],
        "widgets": [True, False],
        "opengl": ["no", "desktop", "es2", "dynamic"],
        "with_qtsvg": [True, False],
        "with_qtimageformats": [True, False],
        "with_qtshadertools": [True, False],
        "with_qtdeclarative": [True, False],
        "with_qttools": [True, False],
        "with_qt5compat": [True, False],
    }

    default_options = {
        "shared": True,
        "fPIC": True,
        "gui": True,
        "widgets": True,
        "opengl": "desktop",
        "with_qtsvg": False,
        "with_qtimageformats": False,
        "with_qtshadertools": False,
        "with_qtdeclarative": False,
        "with_qttools": False,
        "with_qt5compat": False,
    }

    def export_sources(self):
        export_conandata_patches(self)

    def build_requirements(self):
        if cross_building(self):
            self.tool_requires(f"{self.name}/{self.version}")

    def source(self):
        src_data = self.conan_data["sources"][self.version]
        git = Git(self, folder=self.source_folder)
        git.clone(
            url="https://github.com/qt/qt5.git",
            args=[
                "--depth", "1",
                "--branch", src_data["tag"],
            ],
            target=self.source_folder,
        )
        # Init only supported submodules so we never pull qtwebengine/qtdoc/etc.
        git.run("submodule update --init --depth 1 qtbase qtsvg qtimageformats qtshadertools qtdeclarative qttools qt5compat")
        apply_conandata_patches(self)

    def layout(self):
        cmake_layout(self, src_folder="src")

    def generate(self):
        deps = CMakeConfigDeps(self)
        deps.generate()

        submodules = ["qtbase"]
        for opt, mod in (
            ("with_qtsvg", "qtsvg"),
            ("with_qtimageformats", "qtimageformats"),
            ("with_qtshadertools", "qtshadertools"),
            ("with_qtdeclarative", "qtdeclarative"),
            ("with_qttools", "qttools"),
            ("with_qt5compat", "qt5compat"),
        ):
            if getattr(self.options, opt):
                submodules.append(mod)

        if "qt5compat" in submodules and "qtdeclarative" not in submodules:
            submodules.append("qtdeclarative")

        tc = CMakeToolchain(self)
        if cross_building(self):
            qt_host_path = self.dependencies.build["qt"].package_folder
            tc.cache_variables["QT_HOST_PATH"] = qt_host_path.replace("\\", "/")

        tc.cache_variables["QT_BUILD_SUBMODULES"] = ";".join(submodules)
        tc.cache_variables["QT_BUILD_EXAMPLES"] = False
        tc.cache_variables["QT_BUILD_TESTS"] = False
        tc.cache_variables["QT_BUILD_BENCHMARKS"] = False

        tc.cache_variables["FEATURE_gui"] = bool(self.options.gui)
        tc.cache_variables["FEATURE_widgets"] = bool(self.options.widgets)
        tc.cache_variables["INPUT_opengl"] = str(self.options.opengl)
        tc.cache_variables["FEATURE_force_bundled_libs"] = True

        tc.generate()

    def build(self):
        cmake = CMake(self)
        toolchain_file = os.path.join(self.generators_folder, "conan_toolchain.cmake").replace("\\", "/")
        cmake.configure(variables={"CMAKE_TOOLCHAIN_FILE": toolchain_file})
        cmake.build()

    def package(self):
        cmake = CMake(self)
        cmake.install()
        copy(self, "LICENSE*", src=self.source_folder, dst=os.path.join(self.package_folder, "licenses"))

    def package_info(self):
        self.cpp_info.set_property("cmake_find_mode", "none")
        self.cpp_info.set_property("cmake_file_name", "Qt6")
        self.cpp_info.builddirs = [os.path.join("lib", "cmake", "Qt6")]
        self.runenv_info.define_path("QT_PLUGIN_PATH", os.path.join(self.package_folder, "plugins"))
