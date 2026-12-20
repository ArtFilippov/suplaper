from dataclasses import dataclass
from typing import override

from suplaper.catalog import Catalog
from suplaper.gui import Gui
from suplaper.model import Model
from suplaper.storage import Storage
from suplaper.workflow import Workflow


# Web Master coordinates contracts without knowing their transport or implementation.
@dataclass(frozen=True)
class Master(Workflow):
    catalog: Catalog
    storage: Storage
    model: Model
    gui: Gui
    query: str

    @override
    def run(self) -> None:
        paper = self.catalog.paper(self.query)
        self.storage.save(paper)
        identity = paper.identity()
        if not self.storage.ready(identity):
            self.storage.complete(
                identity,
                self.model.analysis(
                    self.storage.paper(identity)
                    .text()
                )
            )
        self.gui.publish(identity)
