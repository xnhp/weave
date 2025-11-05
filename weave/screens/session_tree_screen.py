"""Screen rendering sessions as a branching tree."""

from __future__ import annotations

from typing import Callable, Iterable, Optional, Dict
from pathlib import Path

from textual.app import ComposeResult
from textual.binding import Binding
from textual.screen import Screen
from textual.widgets import Footer, Tree
from textual.widgets._tree import TreeNode as TextualTreeNode
from textual.css.query import NoMatches

from ..session_tree import SessionTreeNode, build_session_forest
from ..sessions import SessionMeta, derive_display_name, discover_sessions
from ..screens.session_overview_screen import SessionOverviewScreen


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
    self._provider = provider or self._default_session_provider
    self._pending_forest: Optional[list[SessionTreeNode]] = None
    self._pending_selected_path: Optional[Path] = None
    self._node_index: Dict[Path, TextualTreeNode[SessionTreeNode]] = {}

  def _default_session_provider(self) -> List[SessionMeta]:
    """Default session provider that uses the app's CLI tool."""
    if hasattr(self.app, '_cli_tool') and self.app._cli_tool:  # type: ignore
      sessions_path = self.app._cli_tool.get_sessions_path()  # type: ignore
      return discover_sessions(sessions_path)
    return []

  def compose(self) -> ComposeResult:
    tree: Tree[SessionTreeNode] = Tree("Sessions", id="session-tree")
    tree.show_root = False
    yield tree
    yield Footer()

  def on_show(self) -> None:
    if self._pending_forest is not None:
      forest = self._pending_forest
      self._pending_forest = None
      selected = self._pending_selected_path
      self._pending_selected_path = None
    else:
      forest = build_session_forest(list(self._provider()))
      selected = None
    self._render_forest(forest, selected_path=selected)

  def refresh_tree(self) -> None:
    forest = build_session_forest(list(self._provider()))
    selected: Optional[Path] = None
    if self.is_mounted:
      try:
        tree = self.query_one(Tree[SessionTreeNode])
        cursor = tree.cursor_node
        if cursor and cursor.data:
          selected = cursor.data.meta.path
      except NoMatches:
        selected = None
    if not self.is_mounted:
      self._pending_forest = forest
      self._pending_selected_path = selected
      return
    self._render_forest(forest, selected_path=selected)

  def _render_forest(
    self,
    forest: list[SessionTreeNode],
    *,
    selected_path: Optional[Path] = None,
  ) -> None:
    tree = self.query_one(Tree[SessionTreeNode])
    tree.clear()
    self._node_index.clear()
    for node in forest:
      self._add_node(tree.root, node)
    target_node: Optional[TextualTreeNode[SessionTreeNode]] = None
    if selected_path is not None:
      target_node = self._node_index.get(selected_path)
    if target_node is None and tree.root.children:
      target_node = tree.root.children[0]
    if target_node is not None:
      tree.move_cursor(target_node)

  def _add_node(
    self,
    parent: TextualTreeNode[SessionTreeNode],
    node: SessionTreeNode,
  ) -> None:
    label = self._format_label(node, parent)
    allow_expand = bool(node.children)
    new_node = parent.add(label, node, allow_expand=allow_expand)
    self._node_index[node.meta.path] = new_node
    if node.children:
      for child in node.children:
        self._add_node(new_node, child)
      new_node.expand()

  def _format_label(
    self,
    node: SessionTreeNode,
    parent: TextualTreeNode[SessionTreeNode],
  ) -> str:
    base = derive_display_name(node.meta)
    is_root_level = parent.data is None
    if is_root_level:
      cwd = SessionOverviewScreen.format_cwd(node.meta)
      if cwd:
        return f"{base} • {cwd}"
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

  def get_selected_session(self) -> Optional[SessionMeta]:
    try:
      tree = self.query_one(Tree[SessionTreeNode])
    except NoMatches:
      return None
    node = tree.cursor_node
    if node and node.data:
      return node.data.meta
    return None

  def select_session(self, path: Path) -> None:
    try:
      tree = self.query_one(Tree[SessionTreeNode])
    except NoMatches:
      self._pending_selected_path = path
      return
    target = self._node_index.get(path)
    if target is None:
      return
    tree.move_cursor(target)


__all__ = ["SessionTreeScreen"]
