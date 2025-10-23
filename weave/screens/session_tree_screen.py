"""Screen rendering sessions as a branching tree."""

from __future__ import annotations

from typing import Callable, Iterable, Optional

from textual.app import ComposeResult
from textual.binding import Binding
from textual.screen import Screen
from textual.widgets import Footer, Tree
from textual.widgets._tree import TreeNode as TextualTreeNode

from ..session_tree import SessionTreeNode, build_session_forest
from ..sessions import SessionMeta, discover_sessions


SessionProvider = Callable[[], Iterable[SessionMeta]]


class SessionTreeScreen(Screen[None]):
  """Screen that visualises sessions as a hierarchical tree."""

  BINDINGS = [
    Binding("escape", "back", "Back"),
    Binding("j", "cursor_down", "Down"),
    Binding("k", "cursor_up", "Up"),
    Binding("l", "level_down", "Enter"),
    Binding("h", "level_up", "Up"),
  ]

  def __init__(self, provider: Optional[SessionProvider] = None) -> None:
    super().__init__()
    self._provider = provider or (lambda: discover_sessions())
    self._pending_forest: Optional[list[SessionTreeNode]] = None

  def compose(self) -> ComposeResult:
    tree: Tree[SessionTreeNode] = Tree("Sessions", id="session-tree")
    tree.show_root = False
    yield tree
    yield Footer()

  def on_show(self) -> None:
    if self._pending_forest is not None:
      forest = self._pending_forest
      self._pending_forest = None
    else:
      forest = build_session_forest(list(self._provider()))
    self._render_forest(forest)

  def refresh_tree(self) -> None:
    forest = build_session_forest(list(self._provider()))
    if not self.is_mounted:
      self._pending_forest = forest
      return
    self._render_forest(forest)

  def _render_forest(self, forest: list[SessionTreeNode]) -> None:
    tree = self.query_one(Tree[SessionTreeNode])
    tree.clear()
    for node in forest:
      self._add_node(tree.root, node)
    if forest and tree.root.children:
      tree.move_cursor(tree.root.children[0])

  def _add_node(
    self,
    parent: TextualTreeNode[SessionTreeNode],
    node: SessionTreeNode,
  ) -> None:
    label = self._format_label(node)
    new_node = parent.add(label, node)
    if node.children:
      for child in node.children:
        self._add_node(new_node, child)
      new_node.expand()

  def _format_label(self, node: SessionTreeNode) -> str:
    name = node.meta.name.strip() if node.meta.name else ""
    base = node.meta.id or node.meta.path.name
    if name:
      return f"{base} — {name}"
    return base

  async def action_back(self) -> None:
    await self.app.pop_screen()

  def action_cursor_down(self) -> None:
    tree = self.query_one(Tree[SessionTreeNode])
    tree.action_cursor_down()

  def action_cursor_up(self) -> None:
    tree = self.query_one(Tree[SessionTreeNode])
    tree.action_cursor_up()

  def action_level_down(self) -> None:
    tree = self.query_one(Tree[SessionTreeNode])
    node = tree.cursor_node
    if node is None or not node.children:
      return
    if not node.is_expanded:
      node.expand()
    tree.move_cursor(node.children[0])

  def action_level_up(self) -> None:
    tree = self.query_one(Tree[SessionTreeNode])
    node = tree.cursor_node
    if node is None or node.parent is None:
      return
    tree.move_cursor(node.parent)


__all__ = ["SessionTreeScreen"]
