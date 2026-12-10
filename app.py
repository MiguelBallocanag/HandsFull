"""Hands Full desktop prototype. UI commands are shared by buttons and camera."""
# Initialize NumPy on the main thread, before creating any Qt worker.
import numpy as np
import os
import json
import sys
from pathlib import Path
from PySide6.QtCore import Qt, QTimer, Slot, QLibraryInfo, QSize, QRectF
from PySide6.QtGui import QPixmap, QShortcut, QKeySequence, QPainter, QPen, QColor, QPainterPath, QFont, QIcon
from PySide6.QtWidgets import (QApplication, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton, QListWidget, QLineEdit, QProgressBar, QStackedWidget,
    QFrame, QMessageBox, QSizePolicy, QListView, QListWidgetItem, QGridLayout, QScrollArea, QCheckBox, QInputDialog)
from core import Session
from mealdb_qt import MealDBClient
from PySide6.QtCore import QUrl
from PySide6.QtGui import QDesktopServices
from camera import Camera

ROOT = Path(__file__).parent
STYLE = (ROOT / 'style.qss').read_text()


def label(text='', name='', wrap=False):
    w = QLabel(text)
    w.setObjectName(name)
    w.setWordWrap(wrap)
    w.setTextFormat(Qt.TextFormat.PlainText)
    return w


def button(text, handler, primary=False):
    w = QPushButton(text)
    w.clicked.connect(handler)
    if primary:
        w.setObjectName('primary')
    return w


def card(name='card', margins=18):
    w = QFrame()
    w.setObjectName(name)
    l = QVBoxLayout(w)
    l.setContentsMargins(margins,margins,margins,margins)
    l.setSpacing(10)
    return w,l


def recipe_pixmap(recipe):
    """Load a local recipe image or a downloaded online image."""
    pix = QPixmap()
    if not recipe:
        return pix
    if recipe.get('mealdb_id'):
        if recipe.get('_image_bytes'):
            pix.loadFromData(recipe['_image_bytes'])
        return pix
    for key in ('photo', 'image'):
        if recipe.get(key):
            pix = QPixmap(str(ROOT / recipe[key]))
            if not pix.isNull():
                break
    return pix


class FoodImage(QLabel):
    """Crop the supplied Figma image to its available space."""
    def __init__(self, radius=20, circle=False):
        super().__init__()
        self.radius, self.circle = radius, circle
        self.setMinimumSize(220, 160)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.source = QPixmap()
        self.placeholder = ''
        self.color = '#dce9b5'

    def set_recipe(self, recipe):
        self.source = recipe_pixmap(recipe)
        self.placeholder = recipe.get('name','') if recipe else ''
        self.color = recipe.get('color','#e2e6d0') if recipe else '#e2e6d0'
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        clip = QPainterPath()
        if self.circle:
            clip.addEllipse(QRectF(self.rect()))
        else:
            clip.addRoundedRect(QRectF(self.rect()), self.radius, self.radius)
        p.setClipPath(clip)
        if not self.source.isNull():
            pix = self.source.scaled(self.size(), Qt.AspectRatioMode.KeepAspectRatioByExpanding, Qt.TransformationMode.SmoothTransformation)
            p.drawPixmap((self.width()-pix.width())//2,(self.height()-pix.height())//2,pix)
        else:
            p.fillRect(self.rect(), QColor(self.color))
            p.setPen(QColor('#183b35'))
            font = p.font(); font.setPixelSize(24); font.setBold(True); p.setFont(font)
            p.drawText(self.rect().adjusted(16,16,-16,-16), int(Qt.AlignmentFlag.AlignCenter) | int(Qt.TextFlag.TextWordWrap), self.placeholder)
        p.end()


class TimerDial(QWidget):
    """Circular countdown indicator; the existing Session owns the actual timer."""
    def __init__(self):
        super().__init__()
        self.setObjectName("timerDial")
        self.setMinimumSize(150,150)
        self.setMaximumHeight(190)
        self.ratio = 1.0
        l = QVBoxLayout(self)
        l.setContentsMargins(15,15,15,15)
        l.addStretch()
        self.time = label('00:00','timer')
        self.time.setAlignment(Qt.AlignmentFlag.AlignCenter)
        l.addWidget(self.time)
        self.status = label('READY','eyebrow')
        self.status.setAlignment(Qt.AlignmentFlag.AlignCenter)
        l.addWidget(self.status)
        l.addStretch()

    def paintEvent(self,event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        d = min(self.width(), self.height()) - 18
        x,y = (self.width()-d)//2,(self.height()-d)//2
        pen = QPen(QColor('#e2e6d8'),9,Qt.PenStyle.SolidLine,Qt.PenCapStyle.RoundCap)
        p.setPen(pen); p.drawEllipse(x,y,d,d)
        pen.setColor(QColor('#638275')); p.setPen(pen)
        p.drawArc(x,y,d,d,90*16,-int(360*16*max(0,min(1,self.ratio))))
        p.end()


class Window(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle('Hands Full | Touchless kitchen assistant')
        self.resize(1320, 850); self.setMinimumSize(980, 690)
        self.state = Session(json.loads((ROOT/'recipes.json').read_text()))
        self.last_action = ''; self.camera = None; self.timer_was_running = False
        self.guide_return = 0; self.timer_scale = 1; self.timer_key = None
        root = QVBoxLayout(self); root.setContentsMargins(24,14,24,12); root.setSpacing(10)
        header = QHBoxLayout(); header.setSpacing(16)
        header.addWidget(label('✋️','brandmark')); header.addWidget(label('Hands Full','brand'))
        header.addStretch()
        self.recipes_nav=button('Recipes',self.go_home); self.recipes_nav.setObjectName('nav'); header.addWidget(self.recipes_nav)
        self.guide_nav=button('Gesture guide',self.guide); self.guide_nav.setObjectName('nav'); header.addWidget(self.guide_nav)
        header.addStretch()
        self.active_button = button('● Gestures active',lambda: self.dispatch('toggle')); self.active_button.setObjectName('active'); header.addWidget(self.active_button)
        root.addLayout(header)
        rule=QFrame(); rule.setObjectName('rule'); rule.setFixedHeight(1); root.addWidget(rule)
        # One real camera preview is reparented between pages, so the camera
        # worker stays alive when moving between the recipe and guide.
        self.camera_panel, camera_layout = card('cameraPanel',12)
        self.camera_panel.setFixedWidth(292)
        camera_layout.addWidget(label('CAMERA  ·  LIVE VIEW','eyebrow'))
        self.preview=label('Camera off','preview'); self.preview.setAlignment(Qt.AlignmentFlag.AlignCenter); self.preview.setFixedSize(264,198)
        camera_layout.addWidget(self.preview,0,Qt.AlignmentFlag.AlignHCenter)
        self.camera_status=label('Camera off','muted',True); camera_layout.addWidget(self.camera_status)
        self.camera_button=button('Start camera',self.start_camera); camera_layout.addWidget(self.camera_button)
        self.pages = QStackedWidget(); root.addWidget(self.pages,1)
        self.camera_slots=[]
        self.feedback = label('Choose a recipe to get started.','feedback',True); root.addWidget(self.feedback)
        footer=QHBoxLayout(); footer.addWidget(label('Cook freely. Touch less.','muted')); footer.addStretch(); footer.addWidget(label('Camera processing stays on your device.','muted')); root.addLayout(footer)
        self.online_recipes = []
        self.online_query = None
        self.mealdb = MealDBClient(self)
        self.mealdb.results.connect(self.online_results)
        self.mealdb.failed.connect(self.online_failed)
        self.mealdb.image_ready.connect(self.online_image_ready)
        self.ingredient_checks = {}
        self.ingredient_line_cache = ()
        self.build_home(); self.build_cook(); self.build_finish(); self.build_guide()
        self.build_toast()
        self.pages.currentChanged.connect(self.place_camera)
        self.place_camera(0)
        for key,cmd in [('Left','previous'),('Right','next'),('Return','confirm'),('I','ingredients'),('U','undo'),('G','toggle')]:
            shortcut=QShortcut(QKeySequence(key),self); shortcut.activated.connect(lambda c=cmd: self.dispatch(c) if not self.search.hasFocus() else None)
        self.tick = QTimer(self); self.tick.timeout.connect(self.update_timer); self.tick.start(100)
        self.filter_recipes(''); self.render()


    def build_toast(self):
        """Create the temporary action-confirmation overlay without blocking normal controls."""
        from PySide6.QtCore import QVariantAnimation, QSequentialAnimationGroup, QEasingCurve
        from PySide6.QtWidgets import QGraphicsOpacityEffect

        self.toast = QFrame(self)
        self.toast.setObjectName('toast')
        self.toast.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.toast.hide()
        outer = QHBoxLayout(self.toast)
        outer.setContentsMargins(15, 11, 15, 11)
        outer.setSpacing(12)
        self.toast_icon = label('✓', 'toastIcon')
        self.toast_icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        outer.addWidget(self.toast_icon, 0, Qt.AlignmentFlag.AlignVCenter)
        text_col = QVBoxLayout()
        text_col.setSpacing(3)
        self.toast_title = label('ACTION COMPLETE', 'toastTitle')
        self.toast_message = label('', 'toastMessage', True)
        text_col.addWidget(self.toast_title)
        text_col.addWidget(self.toast_message)
        outer.addLayout(text_col, 1)

        self.toast_progress = 0.0
        self.toast_opacity = QGraphicsOpacityEffect(self.toast)
        self.toast_opacity.setOpacity(0.0)
        self.toast.setGraphicsEffect(self.toast_opacity)
        self.toast_animation = QSequentialAnimationGroup(self)

        def apply_progress(value):
            self.toast_progress = float(value)
            self.toast_opacity.setOpacity(self.toast_progress)
            self.place_toast()

        enter = QVariantAnimation()
        enter.setStartValue(0.0)
        enter.setEndValue(1.0)
        enter.setDuration(180)
        enter.setEasingCurve(QEasingCurve.Type.OutCubic)
        enter.valueChanged.connect(apply_progress)
        self.toast_animation.addAnimation(enter)
        self.toast_animation.addPause(1250)
        leave = QVariantAnimation()
        leave.setStartValue(1.0)
        leave.setEndValue(0.0)
        leave.setDuration(220)
        leave.setEasingCurve(QEasingCurve.Type.InCubic)
        leave.valueChanged.connect(apply_progress)
        self.toast_animation.addAnimation(leave)
        self.toast_animation.finished.connect(self.toast.hide)

    def place_toast(self):
        """Position the feedback overlay relative to the current window size."""
        if not hasattr(self, 'toast'):
            return
        w = min(410, max(260, self.width() - 48))
        h = 84
        x = (self.width() - w) // 2
        # Keep the toast above the footer; slide upward by 14 pixels on entry.
        y = max(8, self.height() - h - 72) + round(14 * (1 - self.toast_progress))
        self.toast.setGeometry(x, y, w, h)

    def show_action_toast(self, title, message, icon='✓'):
        # A new action replaces the previous toast instead of stacking messages.
        """Display a short confirmation of the command and its result."""
        self.toast_animation.stop()
        self.toast_animation.setCurrentTime(0)
        self.toast_icon.setText(icon)
        self.toast_title.setText(title)
        self.toast_message.setText(message)
        self.toast_progress = 0.0
        self.toast_opacity.setOpacity(0.0)
        self.place_toast()
        self.toast.show()
        self.toast.raise_()
        self.toast_animation.start()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.place_toast()

    def scroll_page(self):
        scroll=QScrollArea(); scroll.setWidgetResizable(True); scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        page=QWidget(); page.setObjectName('page'); scroll.setWidget(page); self.pages.addWidget(scroll)
        l=QVBoxLayout(page); l.setContentsMargins(16,16,16,18); l.setSpacing(18)
        return page,l

    def camera_slot(self, layout):
        """Create a location in the interface for the shared camera panel."""
        holder=QWidget(); holder.setObjectName('cameraHolder'); holder.setFixedWidth(292)
        slot=QVBoxLayout(holder); slot.setContentsMargins(0,0,0,0); slot.setSpacing(0)
        layout.addWidget(holder,0,Qt.AlignmentFlag.AlignTop)
        self.camera_slots.append(slot)

    def place_camera(self,index):
        """Move the shared camera panel to the active screen."""
        if 0 <= index < len(self.camera_slots):
            self.camera_slots[index].addWidget(self.camera_panel)
            self.camera_panel.show()
        for nav,active in [(self.recipes_nav,index!=3),(self.guide_nav,index==3)]:
            nav.setProperty('selected',active); nav.style().unpolish(nav); nav.style().polish(nav)

    def build_home(self):
        """Build the recipe browser and its selection controls."""
        page,l=self.scroll_page()
        intro=QHBoxLayout(); intro.setSpacing(24); l.addLayout(intro)
        text=QVBoxLayout(); text.setSpacing(10); intro.addLayout(text,1)
        text.addStretch(); text.addWidget(label('✦  READY WHEN YOUR HANDS AREN’T','eyebrow'))
        text.addWidget(label('What are we\ncooking today?','heroHeading',True))
        text.addWidget(label('Pick a recipe and let simple hand gestures guide you from prep to plate.','introText',True)); text.addStretch()
        self.camera_slot(intro)
        hero=QFrame(); hero.setObjectName('featured'); hero.setMinimumHeight(355); hl=QHBoxLayout(hero); hl.setContentsMargins(12,12,12,12); hl.setSpacing(0)
        self.hero_image=FoodImage(); hl.addWidget(self.hero_image,11)
        copy=QWidget(); copy.setObjectName('heroCopy'); cl=QVBoxLayout(copy); cl.setContentsMargins(28,22,28,22); cl.setSpacing(13)
        self.hero_tag=label('TODAY’S PICK','heroTag'); cl.addWidget(self.hero_tag,0,Qt.AlignmentFlag.AlignLeft)
        self.hero_title=label('','featureTitle',True); cl.addWidget(self.hero_title)
        self.hero_description=label('','featureBody',True); cl.addWidget(self.hero_description)
        self.hero_facts=label('','featureFacts',True); cl.addWidget(self.hero_facts)
        cl.addStretch(); self.start_button=button('Start cooking  →',lambda:self.dispatch('confirm'),True); cl.addWidget(self.start_button)
        cl.addWidget(label('👍  Or show a thumbs up to open','featureHint',True)); self.source_button=button('View original on TheMealDB ↗', self.open_recipe_source); self.source_button.hide(); cl.addWidget(self.source_button); hl.addWidget(copy,9); l.addWidget(hero)
        row=QHBoxLayout(); title=QVBoxLayout(); title.setSpacing(3); title.addWidget(label('MORE TO TRY','eyebrow')); title.addWidget(label('Quick weeknight wins','heading')); row.addLayout(title); row.addStretch(); row.addWidget(label('☝️  Swipe left or right to browse','muted')); l.addLayout(row)
        search_row=QHBoxLayout()
        self.search=QLineEdit(); self.search.setPlaceholderText('Search recipes…'); self.search.textChanged.connect(self.filter_recipes); search_row.addWidget(self.search,1)
        self.online_button=button('Search online',self.search_online); search_row.addWidget(self.online_button); self.search.returnPressed.connect(self.search_online); l.addLayout(search_row)
        self.online_status=label('Search local recipes, or search TheMealDB online.','muted',True); l.addWidget(self.online_status)
        self.list=QListWidget(); self.list.setFlow(QListView.Flow.LeftToRight); self.list.setWrapping(False); self.list.setSpacing(8); self.list.setIconSize(QSize(92,70)); self.list.setFixedHeight(120); self.list.setHorizontalScrollMode(QListWidget.ScrollMode.ScrollPerPixel)
        self.list.currentRowChanged.connect(self.update_featured); self.list.itemClicked.connect(lambda item: self.show_action_toast('RECIPE SELECTED', item.text().splitlines()[0])); self.list.itemDoubleClicked.connect(lambda _:self.dispatch('confirm')); l.addWidget(self.list)
        l.addStretch()

    def filter_recipes(self, query):
        """Update the displayed recipes to match the search query."""
        query = query.strip()
        if query != self.online_query:
            self.mealdb.cancel()
            self.online_query = None
            self.online_recipes = []
            self.online_button.setEnabled(True)
            self.online_status.setText('Search local recipes, or search TheMealDB online.')
        self.refresh_recipe_list(query)

    def refresh_recipe_list(self, query):
        """Render local matches and any results for this exact online search."""
        self.filtered=[r for r in self.state.recipes if query.casefold() in r['name'].casefold()]
        if query == self.online_query:
            self.filtered.extend(self.online_recipes)
        self.list.clear()
        for r in self.filtered:
            item=QListWidgetItem(r.get('short_name',r['name'])+'\n'+r.get('meta',''))
            self.set_recipe_icon(item,r)
            item.setSizeHint(QSize(285,90)); self.list.addItem(item)
        self.list.setCurrentRow(0 if self.filtered else -1)
        self.update_featured(self.list.currentRow())

    def set_recipe_icon(self,item,recipe):
        pix=recipe_pixmap(recipe)
        if not pix.isNull():
            pix=pix.scaled(84,66,Qt.AspectRatioMode.KeepAspectRatioByExpanding,Qt.TransformationMode.SmoothTransformation)
            pix=pix.copy((pix.width()-84)//2,(pix.height()-66)//2,84,66)
            item.setIcon(QIcon(pix))

    def search_online(self):
        """Send an explicit recipe-name search without blocking cooking or gestures."""
        query=self.search.text().strip()
        if not query:
            self.online_status.setText('Enter a recipe name first.'); return
        if not self.online_button.isEnabled(): return
        self.online_query=query; self.online_recipes=[]
        self.refresh_recipe_list(query)
        self.online_button.setEnabled(False)
        self.online_status.setText('Searching TheMealDB…')
        self.mealdb.search(query)

    def online_results(self,query,recipes):
        if query != self.online_query or query != self.search.text().strip(): return
        self.online_recipes=recipes
        self.refresh_recipe_list(query)
        self.online_button.setEnabled(True)
        self.online_status.setText(f'{len(recipes)} online recipes · Recipe data and imagery: TheMealDB' if recipes else 'No online recipes found. Try another name.')
        for recipe in recipes:
            self.mealdb.image(query,recipe)

    def online_failed(self,query,message):
        if query != self.online_query: return
        self.online_button.setEnabled(True)
        self.online_status.setText(message)

    def online_image_ready(self,query,recipe,data):
        if query != self.online_query: return
        recipe['_image_bytes']=data
        for row,r in enumerate(self.filtered):
            if r is recipe:
                self.set_recipe_icon(self.list.item(row),recipe)
                if row == self.list.currentRow(): self.hero_image.set_recipe(recipe)
                break
        if self.state.recipe is recipe and self.state.finished:
            self.finish_image.set_recipe(recipe)

    def open_recipe_source(self):
        row=self.list.currentRow()
        if 0 <= row < len(self.filtered):
            url=self.filtered[row].get('source_url')
            if url: QDesktopServices.openUrl(QUrl(url))

    def update_featured(self,row):
        """Refresh the featured recipe when the highlighted item changes."""
        r=self.filtered[row] if 0<=row<len(self.filtered) else None
        self.hero_image.set_recipe(r); self.start_button.setEnabled(r is not None)
        self.source_button.setVisible(bool(r and r.get('source_url')))
        self.hero_tag.setText('TODAY’S PICK' if r and r is self.state.recipes[0] else 'SELECTED RECIPE' if r else 'NO RESULTS')
        self.hero_title.setText(r['name'] if r else 'No recipes found')
        self.hero_description.setText(r.get('description','') if r else 'Try a different search.')
        self.hero_facts.setText(f"{r.get('meta','')}   ·   {len(r['steps'])} steps" if r else '')

    def build_cook(self):
        """Build the cooking screen with instructions, ingredients and timer controls."""
        page,l=self.scroll_page()
        top=QHBoxLayout(); top.addWidget(button('← All recipes',self.go_home)); top.addStretch(); self.recipe_name=label('','heading',True); top.addWidget(self.recipe_name,1); top.addStretch(); top.addWidget(button('↶ Undo',lambda:self.dispatch('undo'))); l.addLayout(top)
        content=QHBoxLayout(); content.setSpacing(12); l.addLayout(content,1)
        self.ingredient_box,il=card(); self.ingredient_box.setMinimumWidth(200); self.ingredient_box.setMaximumWidth(275); content.addWidget(self.ingredient_box,3)
        il.addWidget(label('INGREDIENTS','eyebrow')); il.addWidget(label('Everything you’ll need','panelHeading',True))
        servings=QHBoxLayout(); self.servings_caption=label('Serves','muted'); servings.addWidget(self.servings_caption); servings.addStretch(); self.servings_minus=button('−',lambda:self.servings(-1)); servings.addWidget(self.servings_minus); self.serving_count=label('','panelHeading'); self.serving_count.setAlignment(Qt.AlignmentFlag.AlignCenter); servings.addWidget(self.serving_count); self.servings_plus=button('+',lambda:self.servings(1)); servings.addWidget(self.servings_plus); il.addLayout(servings)
        self.serving_note=label("Original serving size unknown",'muted',True); self.serving_note.setToolTip("Unclear amounts stay unchanged; check quantities in the instructions when adjusting batch size."); self.serving_note.hide(); il.addWidget(self.serving_note)
        self.original_servings_button=button('Set original servings', self.edit_original_servings); self.original_servings_button.hide(); il.addWidget(self.original_servings_button)
        self.ingredients_widget = QWidget(); self.ingredients_layout = QVBoxLayout(self.ingredients_widget); self.ingredients_layout.setContentsMargins(0,0,0,0); self.ingredients_layout.setSpacing(8); self.ingredients_layout.addStretch()
        scroll=QScrollArea(); scroll.setWidgetResizable(True); scroll.setFrameShape(QFrame.Shape.NoFrame); scroll.setWidget(self.ingredients_widget); scroll.setMinimumHeight(220); il.addWidget(scroll,1)
        il.addWidget(button('✌  Hide ingredients',lambda:self.dispatch('ingredients')))
        instruction_box,ins=card(); content.addWidget(instruction_box,6)
        self.show_ingredients=button('✌  Show ingredients',lambda:self.dispatch('ingredients')); ins.addWidget(self.show_ingredients)
        self.step_info=label('','eyebrow'); ins.addWidget(self.step_info); self.progress=QProgressBar(); self.progress.setTextVisible(False); ins.addWidget(self.progress)
        self.step_number=label('01','stepNumber'); ins.addWidget(self.step_number)
        self.step_title=label('','stepTitle',True); ins.addWidget(self.step_title)
        self.instruction=label('','instruction',True)
        instruction_scroll=QScrollArea(); instruction_scroll.setWidgetResizable(True); instruction_scroll.setFrameShape(QFrame.Shape.NoFrame); instruction_scroll.setWidget(self.instruction); ins.addWidget(instruction_scroll,1)
        self.tip=label('','tip',True); ins.addWidget(self.tip)
        nav=QHBoxLayout(); self.prev=button('← Previous',lambda:self.dispatch('previous')); nav.addWidget(self.prev); self.next=button('Next →',lambda:self.dispatch('next'),True); nav.addWidget(self.next); ins.addLayout(nav)
        ins.addWidget(label('☝  Point up and swipe left or right','muted',True))
        right=QVBoxLayout(); right.setSpacing(10); content.addLayout(right,3)
        timer,tl=card(); timer.setFixedWidth(292); right.addWidget(timer)
        camrow=QHBoxLayout(); right.addLayout(camrow); self.camera_slot(camrow); right.addStretch()
        th=QHBoxLayout(); th.addWidget(label('◷  TIMER','eyebrow')); th.addStretch(); th.addWidget(button('↻',self.reset_timer)); tl.addLayout(th)
        self.dial=TimerDial(); self.timer_label=self.dial.time; self.timer_status=self.dial.status; tl.addWidget(self.dial)
        self.timer_button=button('Start timer',lambda:self.dispatch('confirm'),True); tl.addWidget(self.timer_button)
        self.online_timer_note=label('Manual timer · 60 s default (not recipe-specific)','muted',True); self.online_timer_note.hide(); tl.addWidget(self.online_timer_note)
        tl.addWidget(label('👍 Start / pause    ✊ Reset after timer command','muted',True)); tl.addWidget(label('✋ Hold palm 0.65 s to toggle gestures','muted',True)); tl.addWidget(label('Additional timers: planned','muted',True))

    def build_finish(self):
        """Build the recipe completion screen."""
        page,l=self.scroll_page(); row=QHBoxLayout(); l.addLayout(row,1)
        center=QVBoxLayout(); center.setSpacing(14); row.addLayout(center,1); center.addStretch()
        self.finish_image=FoodImage(circle=True); self.finish_image.setFixedSize(240,240); center.addWidget(self.finish_image,0,Qt.AlignmentFlag.AlignHCenter)
        badge=label('✦  RECIPE COMPLETE','eyebrow'); badge.setAlignment(Qt.AlignmentFlag.AlignCenter); center.addWidget(badge)
        self.finish_text=label('You did it!','celebration',True); self.finish_text.setAlignment(Qt.AlignmentFlag.AlignCenter); center.addWidget(self.finish_text)
        self.finish_message=label('','closing',True); self.finish_message.setAlignment(Qt.AlignmentFlag.AlignCenter); center.addWidget(self.finish_message)
        actions=QHBoxLayout(); actions.addStretch(); actions.addWidget(button('Return home →',self.go_home,True)); actions.addWidget(button('Cook this again',self.restart)); actions.addWidget(button('Undo completion',lambda:self.dispatch('undo'))); actions.addStretch(); center.addLayout(actions); center.addStretch()
        self.camera_slot(row)

    def build_guide(self):
        """Build the gesture reference and practice interface."""
        page,l=self.scroll_page(); intro=QHBoxLayout(); l.addLayout(intro)
        text=QVBoxLayout(); text.setSpacing(10); intro.addLayout(text,1); text.addStretch()
        text.addWidget(label('✋️  GESTURE GUIDE','eyebrow')); text.addWidget(label('Your hands are\nall you need.','heroHeading',True))
        text.addWidget(label('Six simple gestures keep your recipe moving, your screen clean, and your cooking in flow.','introText',True))
        self.practice=label('Practice mode is listening — start the camera to try a gesture.','practiceBanner',True); text.addWidget(self.practice); text.addStretch()
        self.camera_slot(intro)
        title=QHBoxLayout(); left=QVBoxLayout(); left.addWidget(label('THE BASICS','eyebrow')); left.addWidget(label('Learn the moves','heading')); title.addLayout(left); title.addStretch(); title.addWidget(label('Keep your hand inside the camera frame.','muted',True)); l.addLayout(title)
        grid=QGridLayout(); grid.setSpacing(15); l.addLayout(grid)
        entries=[('☝️ ➡️','Next','Swipe right','Point upward and move your hand right to advance.'),('⬅️ ☝️','Back','Swipe left','Point upward and move your hand left to go back.'),('👍','Select','Thumbs up','Open a recipe, or start and pause a timer.'),('✌️','Ingredients','Peace sign','Show or hide your ingredients list.'),('✊','Undo','Make a fist','Undo your last action, or reset after a timer command.'),('✋','Pause','Hold open palm','Hold for 0.65 seconds to pause or resume gestures.')]
        for i,(mark,action,title,desc) in enumerate(entries):
            tile,tl=card('gestureCard',16); tile.setMinimumHeight(205)
            tl.addWidget(label(f'{i+1:02d}','eyebrow'))
            emoji=label(mark,'gestureIcon'); emoji.setAlignment(Qt.AlignmentFlag.AlignCenter); emoji.setMinimumHeight(75)
            if sys.platform=='darwin':
                emoji.setStyleSheet("font-family: 'Apple Color Emoji'; font-size: 52px;")
            tl.addWidget(emoji); tl.addWidget(label(action.upper(),'actionChip'),0,Qt.AlignmentFlag.AlignLeft); tl.addWidget(label(title,'panelHeading',True)); tl.addWidget(label(desc,'muted',True)); tl.addStretch(); grid.addWidget(tile,i//3,i%3)
        note,nl=card('guideNote',20); nl.addWidget(label('FOR BEST RESULTS','featureHint')); nl.addWidget(label('Give the camera a clear view','noteTitle',True)); nl.addWidget(label('Face your palm toward the screen, stay about an arm’s length away, and use deliberate movements. A short confirmation appears after every recognized gesture.','featureBody',True)); nl.addWidget(button('← Return to recipe / home',self.leave_guide,True),0,Qt.AlignmentFlag.AlignLeft); l.addWidget(note)


    def set_ingredient_checked(self, index, checked):
        """Remember which ingredients the cook has checked off."""
        if not self.state.recipe:
            return
        key = self.state.recipe['name']
        selected = self.ingredient_checks.setdefault(key, set())
        if checked:
            selected.add(index)
        else:
            selected.discard(index)

    def refresh_ingredient_checklist(self):
        """Refresh the ingredient controls to reflect the current recipe state."""
        if not self.state.recipe:
            return
        lines = tuple(self.state.ingredient_lines())
        key = self.state.recipe['name']
        checked = self.ingredient_checks.setdefault(key, set())
        while self.ingredients_layout.count():
            item = self.ingredients_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()
        for i, line in enumerate(lines):
            box = QCheckBox(line)
            box.setChecked(i in checked)
            box.toggled.connect(lambda value, idx=i: self.set_ingredient_checked(idx, value))
            self.ingredients_layout.addWidget(box)
        self.ingredients_layout.addStretch()
        self.ingredient_line_cache = lines

    def guide(self):
        """Enter gesture practice while remembering the previous screen."""
        if self.pages.currentIndex()!=3:
            self.guide_return=self.pages.currentIndex(); self.pages.setCurrentIndex(3)
            self.feedback.setText('Gesture practice — recipe actions are disabled here.')

    def leave_guide(self):
        """Return from practice to the previous application screen."""
        self.pages.setCurrentIndex(self.guide_return); self.render(); self.feedback.setText('Back to cooking' if self.state.recipe else 'Choose a recipe')

    def start_camera(self):
        """Initialize the camera worker and connect its signals to the interface, or request a stop."""
        if self.camera and self.camera.isRunning():
            self.camera.requestInterruption(); self.camera_button.setEnabled(False); return
        # Initialize OpenCV and MediaPipe here on the GUI thread, after Qt
        # has started. This avoids both background NumPy initialization and
        # computer-vision imports interfering with Qt platform discovery.
        try:
            self.camera = Camera(self)
        except Exception as exc:
            self.camera_status.setText(f'Camera initialization: {exc}')
            return
        self.camera.frame.connect(self.show_frame)
        self.camera.status.connect(self.camera_status.setText)
        self.camera.command.connect(self.camera_command)
        self.camera.finished.connect(self.camera_stopped)
        self.camera_button.setText('Stop camera')
        self.camera_status.setText('Starting camera…')
        self.camera.start()

    def camera_stopped(self):
        """Restore the camera controls and preview when the worker stops."""
        self.camera_button.setEnabled(True); self.camera_button.setText('Start camera'); self.preview.clear(); self.preview.setText('Camera off')
        if not self.camera_status.text().startswith('Camera:'): self.camera_status.setText('Camera off')

    def show_frame(self, frame):
        """Display a scaled camera frame in the preview."""
        self.preview.setPixmap(QPixmap.fromImage(frame).scaled(self.preview.size(),Qt.AspectRatioMode.KeepAspectRatio,Qt.TransformationMode.SmoothTransformation))

    @Slot(str)
    def camera_command(self, cmd):
        """Show practice feedback in the guide; otherwise dispatch the recognized gesture."""
        if self.pages.currentIndex()==3:
            names={'next':'Swipe right','previous':'Swipe left','confirm':'Thumbs up','ingredients':'Peace sign','undo':'Fist','toggle':'Open palm'}
            self.practice.setText('✓ Recognized: '+names.get(cmd,cmd))
            return
        self.dispatch(cmd, True)

    def dispatch(self, cmd, gesture=False):
        """Handle shared navigation, confirmation, ingredient, undo and toggle commands from gestures or manual controls."""
        if QApplication.activeModalWidget() is not None:
            return
        s=self.state
        # Keep the reactivation gesture available even when other gestures are paused.
        if gesture and not s.active and cmd!='toggle': return
        message=None
        if self.pages.currentIndex()==3 and cmd!='toggle': return
        if cmd=='toggle':
            s.active=not s.active; message='Gestures active' if s.active else 'Gestures paused — hold open palm to resume'
        elif self.pages.currentIndex()==0:
            if cmd in ('next','previous') and self.filtered:
                old_row = self.list.currentRow()
                row = max(0, min(len(self.filtered)-1, old_row + (1 if cmd == 'next' else -1)))
                self.list.setCurrentRow(row)
                if row == old_row:
                    message = 'Already at last recipe' if cmd == 'next' else 'Already at first recipe'
                else:
                    message = self.filtered[row]['name']
            elif cmd=='confirm' and self.list.currentRow()>=0:
                s.select(self.filtered[self.list.currentRow()]); self.last_action=''; message='Recipe selected'; self.pages.setCurrentIndex(1)
        elif s.recipe:
            if cmd=='undo':
                # Use the fist as timer reset after a timer command; otherwise it means undo.
                if self.last_action=='timer' and not s.finished:
                    s.reset_timer(); self.last_action=''; message='Timer reset'
                elif s.undo(): self.last_action='navigation'; message='Last action undone'
                else: message='Nothing to undo'
            elif s.finished:
                if cmd=='confirm': self.restart(notify=False); message='Recipe restarted'
            elif cmd in ('next','previous'):
                if s.move(1 if cmd=='next' else -1):
                    self.last_action='navigation'; message='Recipe complete!' if s.finished else f'Step {s.step + 1} of {len(s.recipe["steps"])}'
                else: message='Already at first step'
            elif cmd=='ingredients': s.toggle_ingredients(); self.last_action='navigation'; message='Ingredients shown' if s.ingredients else 'Ingredients hidden'
            elif cmd=='confirm': message=s.toggle_timer(); self.last_action='timer'
        if message:
            self.feedback.setText(('Gesture recognized: ' if gesture else '') + message)
            gesture_titles = {
                'next': 'RIGHT SWIPE DETECTED',
                'previous': 'LEFT SWIPE DETECTED',
                'confirm': 'THUMBS UP DETECTED',
                'ingredients': 'PEACE SIGN DETECTED',
                'undo': 'FIST DETECTED',
                'toggle': 'OPEN PALM DETECTED',
            }
            no_change = message in ('Nothing to undo', 'Already at first step', 'Already at last recipe', 'Already at first recipe')
            title = gesture_titles.get(cmd, 'GESTURE DETECTED') if gesture else 'ACTION COMPLETE'
            if no_change:
                title = 'NO CHANGE'
            self.show_action_toast(title, message, '–' if no_change else '✓')
        self.render()

    def servings(self, delta):
        """Adjust servings and refresh the displayed ingredient quantities."""
        previous = self.state.servings if self.state.recipe else 0
        self.state.change_servings(delta)
        if self.state.recipe and self.state.servings != previous:
            self.last_action='navigation'
            batch = self.state.batch_mode
            message = f'Batch size: {self.state.servings:g}×' if batch else ('Serving size increased' if delta > 0 else 'Serving size decreased')
            self.feedback.setText(message)
            self.show_action_toast('BATCH SIZE UPDATED' if batch else 'SERVING SIZE UPDATED', message)
        self.render()

    def edit_original_servings(self):
        """Let the cook supply or clear the original serving count for an online recipe."""
        s = self.state
        if not s.recipe or not s.recipe.get('mealdb_id'):
            return
        count, accepted = QInputDialog.getInt(
            self, 'Original servings',
            'How many servings does the original recipe make?\nEnter 0 if unknown. Changing this resets quantities to the original batch.',
            s.original_servings or 0, 0, 100, 1)
        if accepted and s.set_original_servings(count or None):
            self.last_action = 'navigation'
            message = f'Original servings: {count}' if count else 'Original serving size unknown'
            self.feedback.setText(message)
            self.show_action_toast('SERVING SIZE UPDATED', message)
            self.render()

    def reset_timer(self):
        """Reset the cooking timer and update its interface."""
        self.state.reset_timer(); self.last_action=''; self.feedback.setText('Timer reset'); self.update_timer()
        self.show_action_toast('ACTION COMPLETE', 'Timer reset')

    def restart(self, *, notify=True):
        """Restart the selected recipe from its initial state."""
        self.state.select(self.state.recipe); self.last_action=''; self.pages.setCurrentIndex(1); self.feedback.setText('Recipe restarted'); self.render()
        if notify:
            self.show_action_toast('ACTION COMPLETE', 'Recipe restarted')

    def go_home(self):
        """Leave the current recipe and return to the recipe browser."""
        self.state.deadline=None; self.state.recipe=None; self.state.finished=False; self.pages.setCurrentIndex(0); self.last_action=''; self.feedback.setText('Choose a recipe'); self.render()

    def render(self):
        """Update the visible interface from the current recipe session state."""
        s=self.state; self.active_button.setText('● Gestures active' if s.active else '○ Gestures paused')
        if self.pages.currentIndex()==3: return
        if not s.recipe: return
        if s.finished:
            self.finish_text.setText('You did it!'); self.finish_message.setText(f'Your {s.recipe["name"].lower()} is ready. Take it to the table, enjoy the meal, and leave the screen behind.'); self.finish_image.set_recipe(s.recipe); self.pages.setCurrentIndex(2); return
        self.pages.setCurrentIndex(1)
        self.recipe_name.setText(s.recipe['name'])
        pct=round((s.step+1)/len(s.recipe['steps'])*100)
        self.step_info.setText(f'STEP {s.step+1} OF {len(s.recipe["steps"])}   ·   {pct}%')
        self.progress.setValue(pct)
        step=s.recipe['steps'][s.step]
        self.step_number.setText(f'{s.step+1:02d}')
        online=bool(s.recipe.get('mealdb_id'))
        self.step_title.setText(step.get('title','Current step'))
        self.step_title.setVisible(True)
        self.instruction.setText(step['text'])
        self.tip.setText('✦  COOK’S TIP\n'+step.get('tip','Take your time and prepare the next ingredients.'))
        self.ingredient_box.setVisible(s.ingredients); self.show_ingredients.setVisible(not s.ingredients)
        self.servings_caption.setText('Batch size' if s.batch_mode else 'Serves')
        self.serving_count.setText(f'{s.servings:g}×' if s.batch_mode else str(s.servings))
        low, high = s.serving_bounds
        self.servings_minus.setEnabled(s.servings > low)
        self.servings_plus.setEnabled(s.servings < high)
        if online:
            if s.original_servings is None:
                self.serving_note.setText('Original serving size unknown')
            else:
                source = 'recipe' if s.original_servings == s.recipe.get('original_servings') else 'manual'
                self.serving_note.setText(f'Original servings: {s.original_servings} ({source})')
            self.original_servings_button.setText('Set original servings' if s.batch_mode else 'Edit original servings')
        self.serving_note.setVisible(online)
        self.original_servings_button.setVisible(online)
        self.online_timer_note.setVisible(online)
        self.refresh_ingredient_checklist()
        self.prev.setEnabled(s.step>0)
        self.next.setText('Finish cooking ✓' if s.step==len(s.recipe['steps'])-1 else 'Next step →')
        self.update_timer()

    def update_timer(self):
        """Refresh the timer display and notify the cook when the countdown finishes."""
        s=self.state
        if not s.recipe: self.timer_was_running=False; self.timer_key=None; return
        secs=s.seconds(); self.timer_label.setText(f'{secs//60:02d}:{secs%60:02d}'); running=s.deadline is not None
        key=(id(s.recipe),s.step)
        if self.timer_key!=key and not running: self.timer_scale=max(1,s.duration,secs); self.timer_key=key
        if running and not self.timer_was_running: self.timer_scale=max(1,secs); self.timer_key=key
        self.dial.ratio=secs/max(1,self.timer_scale); self.dial.update()
        self.timer_button.setText('Pause timer' if running else 'Start / resume timer'); self.timer_status.setText('Running' if running else 'Time is up!' if secs==0 else 'Ready / paused')
        if self.timer_was_running and secs==0:
            QApplication.beep(); self.feedback.setText('Timer complete!'); self.show_action_toast('TIMER COMPLETE', 'Time is up!')
        self.timer_was_running=running

    def closeEvent(self,event):
        """Stop the camera worker before closing the window."""
        self.mealdb.cancel()
        if self.camera and self.camera.isRunning():
            self.camera.requestInterruption(); self.camera.wait()
        event.accept()

def configure_qt():
    """Use PySide6's own Qt plugins, not an OpenCV/system Qt installation."""
    if sys.platform == 'darwin':
        plugins = Path(QLibraryInfo.path(QLibraryInfo.LibraryPath.PluginsPath))
        cocoa = plugins / 'platforms' / 'libqcocoa.dylib'
        if not cocoa.is_file():
            # Fallback for the normal PySide6 wheel directory structure.
            import PySide6
            plugins = Path(PySide6.__file__).resolve().parent / 'Qt' / 'plugins'
            cocoa = plugins / 'platforms' / 'libqcocoa.dylib'
        if not cocoa.is_file():
            raise RuntimeError(f'PySide6 Cocoa plugin missing: {cocoa}')
        # Qt plugin discovery can skip files marked hidden on macOS.
        import stat
        hidden_flag = getattr(stat, 'UF_HIDDEN', 0)
        for plugin in plugins.rglob('*.dylib'):
            try:
                flags = plugin.stat().st_flags
                if hidden_flag and flags & hidden_flag:
                    os.chflags(plugin, flags & ~hidden_flag)
                    print(f'Unhid Qt plugin: {plugin.name}', flush=True)
            except OSError as exc:
                print(f'Could not change Qt plugin visibility: {exc}', flush=True)
        os.environ['QT_PLUGIN_PATH'] = str(plugins)
        os.environ['QT_QPA_PLATFORM_PLUGIN_PATH'] = str(plugins / 'platforms')


if __name__ == '__main__':
    configure_qt()
    app = QApplication(sys.argv)
    app.setStyle('Fusion')
    app.setStyleSheet(STYLE)
    window = Window()
    window.show()
    sys.exit(app.exec())
