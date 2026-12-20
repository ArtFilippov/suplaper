from dataclasses import dataclass
from typing import override

from suplaper.gui import Gui
from suplaper.model import Model
from suplaper.storage import Storage
from suplaper.workflow import Workflow


# Web Master coordinates contracts without knowing their transport or implementation.
@dataclass(frozen=True)
class Master(Workflow):
    collection: Workflow
    storage: Storage
    model: Model
    gui: Gui

    @override
    def run(self) -> None:
        self.collection.run()
        for paper in self.storage.papers():
            identity = paper.identity()
            if not self.storage.ready(identity):
                text = paper.text()
                if not text.strip():
                    continue
                self.storage.complete(
                    identity,
                    self.model.analysis(text)
                )
            self.gui.publish(identity)
