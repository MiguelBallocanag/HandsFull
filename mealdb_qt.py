"""Bridge background Python HTTPS requests to the Qt GUI via a result queue."""
from concurrent.futures import ThreadPoolExecutor
from queue import Queue, Empty
from PySide6.QtCore import QObject, QCoreApplication, QTimer, Signal
from mealdb_http import search_recipes, fetch_image


class MealDBClient(QObject):
    results = Signal(str, list)
    failed = Signal(str, str)
    image_ready = Signal(str, object, bytes)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.generation = 0
        self.pending = set()
        self.completed = Queue()
        self.executor = ThreadPoolExecutor(max_workers=4, thread_name_prefix='mealdb')
        self.closed = False
        self.timer = QTimer(self)
        self.timer.setInterval(50)
        self.timer.timeout.connect(self._drain)
        self.timer.start()
        app = QCoreApplication.instance()
        if app is not None:
            app.aboutToQuit.connect(self.shutdown)

    def cancel(self):
        """Ignore old results and cancel queued work when the query changes."""
        self.generation += 1
        for future in tuple(self.pending):
            future.cancel()

    def shutdown(self):
        if self.closed:
            return
        self.closed = True
        self.timer.stop()
        self.cancel()
        self.executor.shutdown(wait=False, cancel_futures=True)

    def _submit(self, kind, query, recipe, worker, arg):
        if self.closed:
            return
        generation = self.generation
        queue = self.completed
        future = self.executor.submit(worker, arg)
        self.pending.add(future)
        # A worker only writes to a thread-safe queue, never to Qt widgets.
        future.add_done_callback(lambda f: queue.put((generation, kind, query, recipe, f)))

    def _drain(self):
        """Deliver finished results on the GUI thread and discard stale responses."""
        while True:
            try:
                generation, kind, query, recipe, future = self.completed.get_nowait()
            except Empty:
                return
            self.pending.discard(future)
            if self.closed or generation != self.generation or future.cancelled():
                continue
            try:
                data = future.result()
            except Exception as exc:
                # Avoid printing URLs, which may include a private API key.
                reason = getattr(exc, 'reason', exc)
                detail = type(reason).__name__
                print(f'TheMealDB {kind} failed: {detail}', flush=True)
                if kind == 'search':
                    self.failed.emit(query, f'Online search unavailable ({detail}). Check your connection and try again.')
                continue
            if kind == 'search':
                self.results.emit(query, data)
            else:
                self.image_ready.emit(query, recipe, data)

    def search(self, query):
        self.cancel()
        self._submit('search', query, None, search_recipes, query)

    def image(self, query, recipe):
        url = recipe.get('image_url')
        if url:
            self._submit('image', query, recipe, fetch_image, url)
