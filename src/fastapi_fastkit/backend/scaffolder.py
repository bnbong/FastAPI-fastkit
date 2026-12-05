# --------------------------------------------------------------------------
# Project scaffolding service.
#
# ``ProjectScaffolder`` is the CLI-layer orchestrator around the generation
# API (``fastapi_fastkit.generation``): it turns the CLI's options into a
# ``GenerationSpec``, asks before overwriting files, picks an installed
# package manager when a virtualenv is created, prints what generation
# reports, creates the virtualenv, installs dependencies and rolls back a
# failed run (restoring the files it overwrote in an existing directory and
# removing only what it created). Generating the files themselves is ``generate``'s job, which
# never prompts, prints or runs a subprocess.
#
# @author bnbong bbbong9@gmail.com
# --------------------------------------------------------------------------
import dataclasses
import os
import re
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, Iterable, List, Literal, Optional, Tuple

import click
from rich.text import Text
from rich.tree import Tree

from fastapi_fastkit.backend.main import (
    ENV_EXAMPLE_FILE,
    ENV_FILE,
    check_package_manager_supported,
    create_venv_with_manager,
    deployment_message,
    install_dependencies_with_manager,
)
from fastapi_fastkit.backend.package_managers import PackageManagerFactory
from fastapi_fastkit.backend.project_builder import PresetLayoutStrategist
from fastapi_fastkit.backend.project_builder.config_schema import (
    normalize_project_config,
)
from fastapi_fastkit.backend.rollback import (
    TargetSnapshot,
    make_directories,
    remove_created_directories,
)
from fastapi_fastkit.core.exceptions import BackendExceptions
from fastapi_fastkit.generation import (
    GenerationError,
    GenerationPlan,
    GenerationResult,
    GenerationSpec,
    ProjectInfo,
    dependency_name_conflict,
    generate,
    plan,
    spec_from_config,
)
from fastapi_fastkit.generation.dependencies import resolve_dependencies
from fastapi_fastkit.generation.guide import Environment
from fastapi_fastkit.generation.metadata import app_module_for
from fastapi_fastkit.generation.metadata import build_metadata as _build_metadata
from fastapi_fastkit.generation.pipeline import (
    apply_feature_overlay,
    symlink_refusal,
    symlinked_targets,
    template_directories,
    writable_paths,
)
from fastapi_fastkit.utils import platform
from fastapi_fastkit.utils.logging import debug_log
from fastapi_fastkit.utils.main import (
    console,
    print_error,
    print_info,
    print_success,
    print_warning,
)
from fastapi_fastkit.utils.messages import Message, capture_messages
from fastapi_fastkit.utils.platform import rmtree_force, stdin_is_interactive

#: The in-project virtualenv the package managers create.
VENV_DIR = ".venv"

#: Files creating the virtualenv and installing may write into the project.
SETUP_ARTIFACTS = ("uv.lock", "poetry.lock", "pdm.lock", ".pdm-python")

#: What a run did about the virtualenv (:attr:`Environment.venv`).
VenvState = Literal["none", "created", "installed"]

#: What a run did about ``.env`` (:attr:`Environment.env_file`).
EnvFileState = Literal["written", "kept", "absent"]


#: Generation messages about its own internal steps. They say nothing a
#: person acts on (the summary, the success message and the next steps cover
#: what was created), so they are printed only with ``--debug``. Warnings,
#: errors and the notes about the selected features are always printed.
INTERNAL_STEP_MESSAGES: Tuple["re.Pattern[str]", ...] = tuple(
    re.compile(pattern)
    for pattern in (
        r"Injected (metadata|project name) into ",
        r"Project metadata injected successfully$",
        r"Preserving template-shipped main\.py for preset ",
        r"Generated \d+ configuration files for selected stack$",
        r"Generated dependency file with \d+ packages$",
        r"Updated (pyproject\.toml|setup\.py) with \d+ dependencies$",
        r"Set .+ in pyproject\.toml for (Poetry|PDM)$",
        r"Generated Docker deployment files$",
        r"Wired generated features into ",
    )
)


def is_internal_step(message: Message) -> bool:
    """Whether ``message`` reports one of generation's internal steps."""
    return message.level in ("info", "success") and any(
        pattern.match(message.text) for pattern in INTERNAL_STEP_MESSAGES
    )


def replay_messages(messages: Iterable[Message], verbose: bool = True) -> None:
    """
    Print messages that generation recorded, in order.

    :param messages: The recorded messages
    :param verbose: Also print the internal-step messages
        (:data:`INTERNAL_STEP_MESSAGES`); without it they only go to the
        debug log
    """
    printers: Dict[str, Callable[..., None]] = {
        "info": print_info,
        "success": print_success,
        "warning": print_warning,
        "error": print_error,
    }
    for message in messages:
        if not verbose and is_internal_step(message):
            debug_log(message.text, "info")
            continue
        printers[message.level](message.text, title=message.title)


def name_clash_message(project_name: str, requirement: str) -> str:
    """
    The refusal for a project named like one of its dependencies.

    A project named like one of its own dependencies (``sqlmodel`` with the
    sqlmodel template) is taken for that package by the installer: the
    dependency is skipped and the app fails on import. The rule itself is
    the generation API's (``dependency_name_conflict``), shared with the web
    generator's form.

    :param project_name: The project's name
    :param requirement: The clashing requirement, as declared
    """
    return (
        f"The project name '{project_name}' is also the name of one of "
        f"its dependencies ({requirement}): the package manager "
        "would take the project for that package and not install it, "
        "so the app could not import it. Choose another project name."
    )


def spec_name_clash(spec: GenerationSpec, template_root: str) -> Optional[str]:
    """The refusal message when ``spec``'s project is named like one of its
    dependencies (``dependency_name_conflict``), or None."""
    requirement = dependency_name_conflict(spec, template_root)
    if requirement is None:
        return None
    return name_clash_message(spec.project.name, requirement)


class ScaffoldCancelled(BackendExceptions):
    """The user declined to go on (e.g. refused the in-place overwrite prompt).

    A subclass of ``BackendExceptions`` so existing callers keep catching
    it, while the CLI can tell a deliberate cancel (exit status 0) from a
    real generation failure (exit status 1).
    """


def cleanup_failed_project(
    project_dir: str,
    user_workspace: str,
    create_project_folder: bool,
    project_dir_pre_existed: bool = False,
) -> None:
    """
    Clean up a partially created project after an error.

    Only deletes a project folder this run created. Two directories must never
    be removed: the user's workspace itself (which is what ``project_dir`` is
    when the template was deployed in place), and a directory that already
    existed before scaffolding started - rolling back into it would delete the
    user's own files along with the half-written project.

    :param project_dir: Directory the failed run was writing into
    :param user_workspace: The workspace scaffolding was launched from
    :param create_project_folder: Whether the run was told to create a folder
    :param project_dir_pre_existed: Whether ``project_dir`` was already on disk
        before the run started
    """
    if not create_project_folder:
        return
    if project_dir_pre_existed:
        debug_log(
            f"Not rolling back {project_dir}: the directory existed before this run",
            "warning",
        )
        return
    if not project_dir or not os.path.exists(project_dir):
        return
    # normcase: Windows paths compare case-insensitively.
    if os.path.normcase(os.path.abspath(project_dir)) == os.path.normcase(
        os.path.abspath(user_workspace)
    ):
        return
    rmtree_force(project_dir, ignore_errors=True)


@dataclass
class ScaffoldOptions:
    """Everything the scaffolder needs to generate one project."""

    project_name: str
    author: str
    author_email: str
    description: str
    package_manager: str
    template: str
    preset_id: Optional[str] = None
    # ``None`` means "keep whatever dependency file the template ships"
    # (``startdemo``); a list replaces it (``init``).
    dependencies: Optional[List[str]] = None
    # Interactive / ``--config`` selections. When present the dynamic
    # config generator runs over the deployed template.
    config: Optional[Dict[str, Any]] = None
    create_project_folder: bool = True
    dry_run: bool = False
    # Skip the "this will overwrite existing files" confirmation. Set by the
    # CLI's ``--yes`` flag. Without it, a run with no terminal to ask refuses
    # to overwrite anything.
    assume_yes: bool = False
    with_venv: bool = True
    with_install: bool = True
    # A complete generation spec (``init``): when set, exactly this spec is
    # generated and ``dependencies`` / ``config`` are not read.
    spec: Optional[GenerationSpec] = None

    @classmethod
    def from_spec(
        cls,
        spec: GenerationSpec,
        *,
        create_project_folder: bool = True,
        dry_run: bool = False,
        with_venv: bool = True,
        with_install: bool = True,
        assume_yes: bool = False,
    ) -> "ScaffoldOptions":
        """
        Options that generate ``spec``.

        The identity, package manager, template and preset fields are
        copied from the spec, so everything that reads them (folder name,
        template lookup, preset layout, messages) agrees with it.

        :param spec: The spec to generate
        :return: The options
        """
        return cls(
            project_name=spec.project.name,
            author=spec.project.author,
            author_email=spec.project.author_email,
            description=spec.project.description,
            package_manager=spec.package_manager,
            template=spec.template,
            preset_id=spec.preset,
            create_project_folder=create_project_folder,
            dry_run=dry_run,
            assume_yes=assume_yes,
            with_venv=with_venv,
            with_install=with_install,
            spec=spec,
        )


@dataclass
class ScaffoldResult:
    """What a completed (or previewed) scaffold produced."""

    project_dir: str
    template: str
    app_module: str
    #: Runtime and development dependencies, merged.
    dependencies: List[str] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)
    venv_path: str = ""
    dry_run: bool = False
    #: The development part of ``dependencies``.
    dev_dependencies: List[str] = field(default_factory=list)
    #: What ``generate`` wrote; None for a preview.
    generation: Optional[GenerationResult] = None
    #: The state the run left behind (folder, virtualenv, ``.env``), for
    #: the next steps; None for a preview.
    environment: Optional[Environment] = None


class ProjectScaffolder:
    """Runs the full project generation pipeline for one set of options."""

    def __init__(self, settings: Any, options: ScaffoldOptions) -> None:
        self.settings = settings
        self.options = options
        if options.config is not None:
            # Second normalisation point (the first is ``--config`` load).
            # Whatever route a config took to get here, the dependency
            # collector, the dynamic config generator and the feature
            # metadata below all read one canonical shape.
            self.options.config = normalize_project_config(options.config, settings)
        self.strategist = PresetLayoutStrategist(options.preset_id)
        self.template_dir = os.path.join(
            settings.FASTKIT_TEMPLATE_ROOT, options.template
        )

    # ----------------------------------------------------------------
    # Public API
    # ----------------------------------------------------------------

    @property
    def verbose(self) -> bool:
        """Whether internal steps are printed too (``--debug``)."""
        return bool(getattr(self.settings, "DEBUG_MODE", False))

    def _files_created_message(
        self, project_dir: str, generated: GenerationResult
    ) -> str:
        """The progress line once the project's files are written."""
        count = len(generated.files)
        noun = "file" if count == 1 else "files"
        if self.options.create_project_folder:
            where = f"the new folder '{self.options.project_name}'"
        else:
            where = f"'{project_dir}'"
        return f"Created {count} project {noun} in {where}."

    @property
    def project_dir(self) -> str:
        """Where the project lands, given the folder-creation choice."""
        if self.options.create_project_folder:
            return os.path.join(self.settings.USER_WORKSPACE, self.options.project_name)
        return str(self.settings.USER_WORKSPACE)

    @property
    def app_module(self) -> str:
        """The uvicorn entrypoint the generated layout will expose.

        Discovered from the template's own ``main.py-tpl`` location so
        ``startdemo`` on any template (not just the preset-backed ones)
        records a correct entrypoint; the preset profile is the fallback.
        """
        return app_module_for(self.template_dir, self.strategist)

    def spec(self, package_manager: Optional[str] = None) -> GenerationSpec:
        """
        The generation spec for these options.

        :param package_manager: Manager to generate for, when it differs from
            the requested one (an installed fallback)
        """
        options = self.options
        if options.spec is not None:
            return dataclasses.replace(
                options.spec,
                package_manager=package_manager or options.spec.package_manager,
            )
        manager = package_manager or options.package_manager
        if options.config:
            # The CLI fills the identity options from the config; they win so
            # a caller can name the project without editing the config.
            config = dict(
                options.config,
                project_name=options.project_name,
                author=options.author,
                author_email=options.author_email,
                description=options.description,
            )
            return spec_from_config(
                config,
                package_manager=manager,
                template=options.template,
                preset=options.preset_id,
                legacy_dependencies=options.dependencies,
            )

        project = ProjectInfo(
            name=options.project_name,
            author=options.author,
            author_email=options.author_email,
            description=options.description,
        )
        if options.dependencies is not None:
            return GenerationSpec(
                project=project,
                template=options.template,
                preset=options.preset_id,
                dependency_files="generated",
                package_manager=manager,
                extra_dependencies=tuple(options.dependencies),
            )
        return GenerationSpec(
            project=project,
            template=options.template,
            preset=options.preset_id,
            package_manager=manager,
        )

    def resolve_dependencies(self) -> List[str]:
        """Return the dependency list (runtime and dev, merged) of the project."""
        deps = resolve_dependencies(self.spec(), self.settings.FASTKIT_TEMPLATE_ROOT)
        return deps.all()

    def build_metadata(self) -> Dict[str, Any]:
        """
        Build the ``[tool.fastapi-fastkit]`` mapping for this project.

        This is the contract other fastkit commands read back: ``runserver``
        takes ``app_module`` from it, ``addroute`` locates the entrypoint
        through it, and ``preset`` / ``features`` document how the project
        was produced.
        """
        return _build_metadata(self.spec(), self.app_module)

    def _plan(self) -> GenerationPlan:
        return plan(
            self.spec(),
            self.project_dir,
            template_root=self.settings.FASTKIT_TEMPLATE_ROOT,
        )

    def preview(self) -> ScaffoldResult:
        """
        Print what a run would create, writing nothing (``--dry-run``).

        :return: The result the real run would have produced, flagged dry.
        """
        self._require_template()

        planned = self._plan()
        dependencies = planned.dependencies.all()
        clash = spec_name_clash(self.spec(), self.settings.FASTKIT_TEMPLATE_ROOT)
        if clash:
            raise BackendExceptions(clash)

        tree = Tree(Text(str(self.project_dir), style="bold"))
        for relative_path in planned.files:
            _add_tree_path(tree, relative_path)
        console.print("\n[bold]Files that would be created:[/bold]")
        console.print(tree)

        packages_tree = Tree("[bold]Packages[/bold]")
        if dependencies:
            for dependency in dependencies:
                # Text, not markup: ``uvicorn[standard]`` keeps its extra.
                packages_tree.add(Text(dependency))
        else:
            packages_tree.add("[dim](none — template ships no dependency list)[/dim]")
        console.print(
            f"\n[bold]Packages that would be installed "
            f"(via {self.options.package_manager}):[/bold]"
        )
        console.print(packages_tree)

        if not self.options.with_venv:
            print_info("--no-venv: no virtual environment would be created.")
        if not self.options.with_install:
            print_info("--no-install: dependencies would not be installed.")

        print_info("Dry run complete — no files were written.")

        return ScaffoldResult(
            project_dir=self.project_dir,
            template=self.options.template,
            app_module=planned.app_module,
            dependencies=dependencies,
            metadata=dict(planned.metadata),
            dry_run=True,
            dev_dependencies=list(planned.dependencies.dev),
        )

    def run(self) -> ScaffoldResult:
        """
        Generate the project.

        Any failure (also Ctrl+C) aborts immediately and rolls back: a
        project folder this run created is removed; in a directory that
        already existed, the files the run overwrote get their original
        content back and the files and directories it created are removed.
        Nothing is written through a symlink in the target directory.

        :return: Details of the generated project
        :raises ScaffoldCancelled: If the user declines the overwrite prompt
        :raises BackendExceptions: If any generation step fails, the target
            holds a symlink generation would write through, or an in-place
            deployment would overwrite files and there is neither ``--yes``
            nor a terminal to confirm it
        """
        self._require_template()

        if self.options.dry_run:
            return self.preview()

        # Before anything is written or asked.
        clash = spec_name_clash(self.spec(), self.settings.FASTKIT_TEMPLATE_ROOT)
        if clash:
            raise BackendExceptions(clash)
        manager = self._effective_package_manager()
        if self.options.with_venv:
            # An installed tool that cannot handle the generated project
            # (Poetry 1.x) would otherwise fail half-way through.
            check_package_manager_supported(self.project_dir, manager)

        paths = self._writable_paths(manager)
        self._refuse_symlinks(paths + [VENV_DIR] if self.options.with_venv else paths)
        if not self._confirm_overwrites(paths):
            raise ScaffoldCancelled("Project creation aborted by user.")

        if self.verbose:
            click.echo(
                deployment_message(
                    self.settings.USER_WORKSPACE,
                    self.options.project_name,
                    self.options.create_project_folder,
                )
            )

        project_dir = os.path.abspath(self.project_dir)
        created_dirs: List[str] = []
        snapshot: Optional[TargetSnapshot] = None
        # An existing virtualenv is too large to copy; a failed run says so.
        venv_kept = self.options.with_venv and os.path.lexists(
            os.path.join(project_dir, VENV_DIR)
        )
        # Whether the user already had a .env, which generation never replaces.
        env_existed = os.path.lexists(os.path.join(project_dir, ENV_FILE))
        try:
            # A fact, not a guess: a directory that appears between a check
            # and its creation is treated as the user's.
            created_dirs = make_directories(project_dir)
            if project_dir not in created_dirs:
                snapshot = TargetSnapshot.take(
                    project_dir,
                    paths,
                    trees=(VENV_DIR,) if self.options.with_venv else (),
                    directories=template_directories(
                        self.spec(manager), self.settings.FASTKIT_TEMPLATE_ROOT
                    ),
                )
            try:
                generated = generate(
                    self.spec(manager),
                    project_dir,
                    template_root=self.settings.FASTKIT_TEMPLATE_ROOT,
                )
            except GenerationError as e:
                replay_messages(e.messages, verbose=self.verbose)
                raise
            replay_messages(generated.messages, verbose=self.verbose)
            print_success(self._files_created_message(project_dir, generated))

            venv_path = self._setup_environment(project_dir, manager)

            result = ScaffoldResult(
                project_dir=project_dir,
                template=self.options.template,
                app_module=generated.app_module,
                dependencies=generated.dependencies.all(),
                metadata=dict(generated.metadata),
                venv_path=venv_path,
                dev_dependencies=list(generated.dependencies.dev),
                generation=generated,
                environment=self._environment(
                    project_dir, generated, venv_path, env_existed
                ),
            )
            # Last: until here a failure (or Ctrl+C) restores from the copies.
            if snapshot is not None:
                snapshot.discard()
            return result

        except BaseException as e:
            debug_log(f"Scaffolding failed, rolling back: {e!r}", "error")
            self._roll_back(project_dir, created_dirs, snapshot, venv_kept)
            raise

    def _environment(
        self,
        project_dir: str,
        generated: GenerationResult,
        venv_path: str,
        env_existed: bool,
    ) -> Environment:
        """
        The state a completed run left behind, as the next steps need it.

        :param project_dir: The generated project
        :param generated: What generation wrote
        :param venv_path: What :meth:`_setup_environment` returned ("" when
            no virtualenv was created)
        :param env_existed: Whether a ``.env`` was there before the run
        """
        # A failed creation or installation raises and rolls the run back,
        # so a run that got here did what its options asked for.
        venv: VenvState = "none"
        if venv_path:
            venv = "installed" if self.options.with_install else "created"
        env_file: EnvFileState = "absent"
        if ENV_FILE in generated.files:
            env_file = "written"
        elif env_existed and os.path.isfile(
            os.path.join(project_dir, ENV_EXAMPLE_FILE)
        ):
            env_file = "kept"
        return Environment(
            folder=(
                self.options.project_name
                if self.options.create_project_folder
                else None
            ),
            venv=venv,
            env_file=env_file,
            # Looked up on the module, so a test can patch it.
            windows=platform.is_windows(),
        )

    def _roll_back(
        self,
        project_dir: str,
        created_dirs: List[str],
        snapshot: Optional[TargetSnapshot],
        venv_kept: bool = False,
    ) -> None:
        """Undo a failed run: see :meth:`run`."""
        if snapshot is not None:
            try:
                failed = snapshot.restore()
            except BaseException:
                # Interrupted (a second Ctrl+C): the copies stay on disk.
                if snapshot.backup_dir is not None:
                    print_warning(
                        "Restoring the existing files was interrupted; their "
                        f"original copies are kept in {snapshot.backup_dir}"
                    )
                raise
            restored = len(snapshot.saved) - len(failed)
            if restored:
                print_info(
                    f"Restored {restored} existing file(s) to their state before "
                    "the run."
                )
            if failed:
                print_warning(
                    f"Could not restore {len(failed)} existing file(s): "
                    f"{', '.join(failed)}. Their original copies are kept in "
                    f"{snapshot.backup_dir}"
                )
        if venv_kept:
            print_warning(
                f"The existing {VENV_DIR} was not restored; it is left as the "
                "failed run left it."
            )
        if project_dir in created_dirs:
            cleanup_failed_project(
                project_dir,
                self.settings.USER_WORKSPACE,
                self.options.create_project_folder,
            )
        remove_created_directories(
            directory for directory in created_dirs if directory != project_dir
        )

    # ----------------------------------------------------------------
    # Pipeline steps
    # ----------------------------------------------------------------

    def _effective_package_manager(self) -> str:
        """
        The package manager the project is generated and set up with.

        Without a virtualenv nothing is installed, so the requested manager
        is used as is and no tool is looked for. With one, an installed
        manager is needed: the requested one when it is there, else the first
        installed one, announced with a warning.

        :raises BackendExceptions: If no package manager is installed
        """
        requested = self.options.package_manager
        if not self.options.with_venv:
            return requested
        effective = PackageManagerFactory.detect_manager(
            self.project_dir, prefer=requested
        )
        if effective != requested:
            print_warning(
                f"{requested} is not installed; the project is set up for "
                f"{effective} instead.",
                title="Package manager",
            )
        return effective

    def _writable_paths(self, manager: str) -> List[str]:
        """Project-relative paths a run with ``manager`` may write."""
        files = plan(
            self.spec(manager),
            self.project_dir,
            template_root=self.settings.FASTKIT_TEMPLATE_ROOT,
        ).files
        paths = writable_paths(files, self.project_dir)
        if self.options.with_venv:
            paths.extend(SETUP_ARTIFACTS)
        return paths

    def _refuse_symlinks(self, paths: List[str]) -> None:
        """Stop before anything is written when the target holds a symlink
        that generation would write through (see
        :func:`~fastapi_fastkit.generation.pipeline.symlinked_targets`).

        :raises BackendExceptions: If there is one
        """
        if not os.path.isdir(self.project_dir):
            return
        links = symlinked_targets(self.project_dir, paths)
        if not links:
            return
        print_warning(
            f"Deploying into '{self.project_dir}' would write through "
            f"{len(links)} symbolic link(s):"
        )
        for relative_path in links:
            console.print(Text(f"  {relative_path}", style="yellow"))
        raise BackendExceptions(symlink_refusal(self.project_dir, links))

    def existing_targets(self, paths: Optional[List[str]] = None) -> List[str]:
        """Project-relative files that already exist and a run may overwrite.

        Meaningful when the target directory exists (an in-place deployment
        into the user's workspace, or a project folder that is already
        there): every path the run may write is checked, not only the
        template's files, so an existing ``pyproject.toml`` or settings
        module that generation rewrites is listed too.

        :param paths: The run's writable paths; computed when omitted
        """
        project_dir = self.project_dir
        if paths is None:
            paths = self._writable_paths(self.options.package_manager)
        return [
            relative_path
            for relative_path in sorted(set(paths))
            # The generated .env never replaces an existing one.
            if relative_path != ENV_FILE
            and os.path.isfile(os.path.join(project_dir, *relative_path.split("/")))
        ]

    def _confirm_overwrites(self, paths: Optional[List[str]] = None) -> bool:
        """Ask before overwriting files that are already in the target directory.

        Returns True when the run may proceed and False when the user
        declines. ``--yes`` skips the prompt. A non-interactive session
        without ``--yes`` cannot be asked, and overwriting the user's files
        unasked is not a safe default, so it fails instead of proceeding.

        :raises BackendExceptions: If files would be overwritten, stdin is not
            interactive and ``assume_yes`` is not set
        """
        if not os.path.isdir(self.project_dir):
            return True

        clashes = self.existing_targets(paths)
        if not clashes:
            return True

        action = (
            "Generating into the existing folder"
            if self.options.create_project_folder
            else "Deploying in place"
        )
        print_warning(
            f"{action} will overwrite {len(clashes)} existing "
            f"file(s) in '{self.project_dir}':"
        )
        for relative_path in clashes:
            console.print(Text(f"  {relative_path}", style="yellow"))

        if self.options.assume_yes:
            print_warning("Proceeding without confirmation (--yes).")
            return True

        if not stdin_is_interactive():
            # Raised before anything is written, so there is nothing to roll
            # back. Not ScaffoldCancelled: nobody declined, and a script must
            # see a non-zero exit status.
            raise BackendExceptions(
                f"{action} would overwrite {len(clashes)} existing "
                f"file(s) in '{self.project_dir}' and there is no terminal to "
                "confirm it; re-run with --yes to allow it."
            )

        return bool(click.confirm("Overwrite these files?", default=False))

    def _require_template(self) -> None:
        if not os.path.exists(self.template_dir):
            raise BackendExceptions(
                f"Template '{self.options.template}' does not exist in "
                f"'{self.settings.FASTKIT_TEMPLATE_ROOT}'."
            )

    def _generate_dynamic_config(
        self, project_dir: str, config: Dict[str, Any]
    ) -> None:
        """Write the feature-driven modules on top of a deployed template.

        Runs the generation pipeline's overlay step
        (:func:`fastapi_fastkit.generation.pipeline.apply_feature_overlay`)
        with this scaffolder's preset layout and prints what it reports.
        """
        with capture_messages() as messages:
            try:
                apply_feature_overlay(
                    project_dir, config, self.strategist, self.app_module
                )
            finally:
                replay_messages(list(messages), verbose=self.verbose)

    def _setup_environment(
        self, project_dir: str, manager: Optional[str] = None
    ) -> str:
        """Create the virtualenv and install dependencies, honouring opt-outs."""
        manager = manager or self.options.package_manager
        # The summary already says what --no-venv / --no-install leave out.
        if not self.options.with_venv:
            if self.verbose:
                print_info("Skipping virtual environment creation (--no-venv).")
            if self.options.with_install:
                print_warning(
                    "Dependencies are not installed without a virtual environment."
                )
            return ""

        venv_path = create_venv_with_manager(project_dir, manager)

        if not self.options.with_install:
            if self.verbose:
                print_info("Skipping dependency installation (--no-install).")
            return venv_path

        install_dependencies_with_manager(project_dir, venv_path, manager)
        return venv_path

    # ----------------------------------------------------------------
    # Helpers
    # ----------------------------------------------------------------

    def _planned_files(self) -> List[str]:
        """
        List the project-relative files a real run would create.

        Template files are reported under their converted names (the ``-tpl``
        marker is stripped on copy), plus the extra modules the dynamic
        config generator writes for the selected features.
        """
        return list(self._plan().files)


def _add_tree_path(tree: Tree, relative_path: str) -> None:
    """Add a ``a/b/c.py`` path to a rich tree, reusing existing branches."""
    node = tree
    parts = relative_path.split("/")
    for part in parts[:-1]:
        existing = None
        for child in node.children:
            if str(child.label) == f"[bold]{part}/[/bold]":
                existing = child
                break
        node = existing if existing is not None else node.add(f"[bold]{part}/[/bold]")
    node.add(Text(parts[-1]))


__all__ = [
    "ProjectScaffolder",
    "ScaffoldCancelled",
    "ScaffoldOptions",
    "ScaffoldResult",
    "cleanup_failed_project",
    "is_internal_step",
    "name_clash_message",
    "replay_messages",
    "spec_name_clash",
]
