"""Rich terminal output: formatted Markdown, highlighted code, diffs and approval."""
from rich.console import Console
from rich.markdown import Markdown
from rich.panel import Panel
from rich.prompt import Confirm
from rich.syntax import Syntax
from rich.text import Text


class DaluUI:
    def __init__(self, console=None):
        self.console = console or Console()

    def banner(self, model, workspace):
        self.console.print()
        self.console.print(Panel.fit(
            "[bold cyan]DALU[/bold cyan]  [dim]Local Python Coding Agent[/dim]\n"
            f"[bold]Model:[/bold] {model}\n"
            f"[bold]Workspace:[/bold] {workspace}\n"
            "[dim]Type /help for commands. File edits and code execution need approval.[/dim]",
            border_style="cyan", title="Welcome",
        ))
        self.console.print()

    def input(self):
        return self.console.input("[bold cyan]You[/bold cyan] [dim]>[/dim] ")

    def answer(self, text):
        """Render Markdown and fenced code as formatted, highlighted terminal output."""
        self.console.print(Panel(
            Markdown(text or "(No answer received.)", code_theme="monokai"),
            title="[bold green]Dalu[/bold green]", border_style="green",
            expand=True, padding=(1, 2),
        ))
        self.console.print()

    def info(self, text):
        self.console.print("[cyan]•[/cyan]", Text(str(text)))

    def warn(self, text):
        self.console.print("[yellow]Warning:[/yellow]", Text(str(text)))

    def error(self, text):
        self.console.print("[bold red]Error:[/bold red]", Text(str(text)))

    def event(self, text):
        value = str(text)
        if value.startswith("[Result] "):
            body = value[len("[Result] "):].strip()
            self.console.print(Panel(Text(body), title="Tool result", border_style="dim"))
        elif value.strip():
            self.console.print(Text(value, style="dim"))

    def code(self, text, filename="example.py"):
        lexer = (
            "python" if filename.lower().endswith(".py")
            else "markdown" if filename.lower().endswith(".md")
            else "text"
        )
        self.console.print(Panel(
            Syntax(text, lexer, theme="monokai", line_numbers=True, word_wrap=False),
            title=Text(filename), border_style="cyan",
        ))

    def files(self, text):
        self.console.print(Panel(Text(text), title="Workspace files", border_style="cyan"))

    def approval(self, description):
        if description.startswith("[Proposed write: "):
            header, _, diff = description.partition("\n")
            self.console.print(Panel(
                Syntax(diff or "(Empty diff)", "diff", theme="monokai", word_wrap=True),
                title=Text(header.strip("[]")), border_style="yellow",
            ))
        else:
            self.warn(description)
        try:
            return Confirm.ask(
                "[yellow]Allow this action?[/yellow]",
                default=False, console=self.console,
            )
        except (EOFError, KeyboardInterrupt):
            return False

    def help(self, content):
        self.console.print(Panel(Text(content), title="Commands", border_style="cyan"))
