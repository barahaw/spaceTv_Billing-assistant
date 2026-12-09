"""New / edit registration form with NL assist, auto pricing and preview."""
from __future__ import annotations

from datetime import date
from typing import Optional

from PySide6.QtCore import QDate, Qt
from PySide6.QtWidgets import (
    QComboBox,
    QDateEdit,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from app.core import pricing
from app.core.pricing import InvalidDurationError
from app.models.subscription import DocumentationType, Subscription
from app.services import (
    distributor_service,
    document_service,
    parsing_service,
    registration_service,
)
from app.services.pricing_service import format_amount
from app.services.registration_service import RegistrationInput
from app.ui.components.common import Card, PageHeader, make_button
from app.ui.document_preview import show_document


class RegistrationPage(QWidget):
    def __init__(self, ctx, parent=None) -> None:
        super().__init__(parent)
        self.ctx = ctx
        self._editing_id: Optional[int] = None
        self._distributors = []
        self._build()
        self.refresh_distributors()
        self.update_price()

    # -- construction -------------------------------------------------------
    def _build(self) -> None:
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        outer.addWidget(scroll)

        content = QWidget()
        scroll.setWidget(content)
        root = QVBoxLayout(content)
        root.setContentsMargins(26, 22, 26, 24)
        root.setSpacing(16)

        self.header = PageHeader(
            "تسجيل اشتراك جديد",
            "أدخل بيانات الاشتراك الاستثنائي ثم أصدر المستند المالي بصيغة A4.",
        )
        root.addWidget(self.header)

        # NL assist card -----------------------------------------------------
        nl_card = Card()
        nl_title = QLabel("المساعد النصي (اختياري)")
        nl_title.setObjectName("CardTitle")
        nl_card.add(nl_title)
        nl_hint = QLabel(
            "الصق رسالة التسجيل أو التفعيل بالعربية، وسيتم استخراج الحقول تلقائيًا "
            "دون أي اتصال بالإنترنت. راجع النتائج قبل الحفظ."
        )
        nl_hint.setObjectName("CardMuted")
        nl_hint.setWordWrap(True)
        nl_card.add(nl_hint)
        self.nl_input = QPlainTextEdit()
        self.nl_input.setPlaceholderText(
            "مثال: اشتراك سنة لمحمد أحمد على عميد، بناءً على طلب عميد مخارزة."
        )
        self.nl_input.setFixedHeight(78)
        nl_card.add(self.nl_input)
        nl_actions = QHBoxLayout()
        analyze_btn = make_button("تحليل النص", "secondary")
        analyze_btn.clicked.connect(self.analyze_text)
        clear_nl = make_button("مسح النص", "ghost")
        clear_nl.clicked.connect(self.nl_input.clear)
        nl_actions.addWidget(analyze_btn)
        nl_actions.addWidget(clear_nl)
        nl_actions.addStretch(1)
        nl_card.add_layout(nl_actions)
        self.nl_result = QLabel("")
        self.nl_result.setWordWrap(True)
        self.nl_result.setVisible(False)
        nl_card.add(self.nl_result)
        root.addWidget(nl_card)

        # Form card ----------------------------------------------------------
        form_card = Card(padding=20)
        grid = QGridLayout()
        grid.setHorizontalSpacing(16)
        grid.setVerticalSpacing(12)
        grid.setColumnStretch(1, 1)
        grid.setColumnStretch(3, 1)

        self.inp_subscriber = QLineEdit()
        self.inp_subscriber.setPlaceholderText("الاسم الكامل للمشترك")
        self.inp_subscriber.textChanged.connect(self.check_duplicates)

        self.inp_type = QLineEdit("شامل — سبيس تڤ")
        self.inp_type.setReadOnly(True)

        self.cmb_duration = QComboBox()
        self.cmb_duration.addItem(pricing.DURATION_LABELS_AR[6], 6)
        self.cmb_duration.addItem(pricing.DURATION_LABELS_AR[12], 12)
        self.cmb_duration.currentIndexChanged.connect(self.update_price)

        self.inp_price = QLineEdit()
        self.inp_price.setReadOnly(True)
        self.inp_price.setStyleSheet("font-weight:800; color:#1E6FD9;")

        self.cmb_distributor = QComboBox()
        self.cmb_distributor.currentIndexChanged.connect(self.check_duplicates)
        manage_btn = make_button("إدارة", "ghost")
        manage_btn.setToolTip("إدارة الموزعين")
        manage_btn.clicked.connect(lambda: self.ctx.navigate("distributors"))
        dist_wrap = QWidget()
        dist_lay = QHBoxLayout(dist_wrap)
        dist_lay.setContentsMargins(0, 0, 0, 0)
        dist_lay.setSpacing(4)
        dist_lay.addWidget(self.cmb_distributor, 1)
        dist_lay.addWidget(manage_btn)

        self.inp_requesting = QLineEdit()
        self.inp_requesting.setPlaceholderText("اسم الشخص الطالب (إن وُجد)")

        self.cmb_doctype = QComboBox()
        for dt in (DocumentationType.NEW_REGISTRATION, DocumentationType.ACTIVATION):
            self.cmb_doctype.addItem(dt.label_ar, dt.value)

        self.date_edit = QDateEdit()
        self.date_edit.setCalendarPopup(True)
        self.date_edit.setDisplayFormat("yyyy-MM-dd")
        self.date_edit.setDate(QDate.currentDate())
        self.date_edit.dateChanged.connect(self.check_duplicates)

        self.txt_notes = QPlainTextEdit()
        self.txt_notes.setFixedHeight(70)
        self.txt_notes.setPlaceholderText("ملاحظات اختيارية...")

        def label(text: str, required: bool = False) -> QLabel:
            lbl = QLabel(text + (" *" if required else ""))
            lbl.setStyleSheet("font-weight:600;")
            return lbl

        r = 0
        grid.addWidget(label("اسم المشترك", True), r, 0)
        grid.addWidget(self.inp_subscriber, r, 1, 1, 3)
        r += 1
        grid.addWidget(label("نوع الاشتراك"), r, 0)
        grid.addWidget(self.inp_type, r, 1)
        grid.addWidget(label("مدة الاشتراك", True), r, 2)
        grid.addWidget(self.cmb_duration, r, 3)
        r += 1
        grid.addWidget(label("السعر (شيكل)"), r, 0)
        grid.addWidget(self.inp_price, r, 1)
        grid.addWidget(label("الحساب المسجل عليه (الموزّع)", True), r, 2)
        grid.addWidget(dist_wrap, r, 3)
        r += 1
        grid.addWidget(label("بناءً على طلب"), r, 0)
        grid.addWidget(self.inp_requesting, r, 1)
        grid.addWidget(label("نوع التوثيق"), r, 2)
        grid.addWidget(self.cmb_doctype, r, 3)
        r += 1
        grid.addWidget(label("تاريخ التسجيل"), r, 0)
        grid.addWidget(self.date_edit, r, 1)
        r += 1
        grid.addWidget(label("ملاحظات"), r, 0, Qt.AlignTop)
        grid.addWidget(self.txt_notes, r, 1, 1, 3)

        form_card.add_layout(grid)

        self.dup_label = QLabel("")
        self.dup_label.setWordWrap(True)
        self.dup_label.setVisible(False)
        form_card.add(self.dup_label)

        root.addWidget(form_card)

        buttons = QHBoxLayout()
        buttons.setSpacing(10)
        self.save_btn = make_button("حفظ وإصدار PDF", "primary")
        self.save_btn.clicked.connect(self.save)
        self.preview_btn = make_button("معاينة المستند", "secondary")
        self.preview_btn.clicked.connect(self.preview)
        self.cancel_btn = make_button("إلغاء", "ghost")
        self.cancel_btn.clicked.connect(self.reset)
        buttons.addWidget(self.save_btn)
        buttons.addWidget(self.preview_btn)
        buttons.addWidget(self.cancel_btn)
        buttons.addStretch(1)
        root.addLayout(buttons)
        root.addStretch(1)

    # -- data helpers -------------------------------------------------------
    def refresh_distributors(self) -> None:
        current = self.cmb_distributor.currentData()
        self._distributors = distributor_service.list_distributors()
        self.cmb_distributor.blockSignals(True)
        self.cmb_distributor.clear()
        self.cmb_distributor.addItem("— اختر الموزّع —", None)
        for d in self._distributors:
            self.cmb_distributor.addItem(d.name, d.id)
        if current is not None:
            idx = self.cmb_distributor.findData(current)
            if idx >= 0:
                self.cmb_distributor.setCurrentIndex(idx)
        self.cmb_distributor.blockSignals(False)
        self.check_duplicates()

    def update_price(self) -> None:
        duration = self.cmb_duration.currentData()
        try:
            price = pricing.price_for(int(duration))
            self.inp_price.setText(
                f"{format_amount(price)} شيكل  ({pricing.CURRENCY_SYMBOL_AR})"
            )
        except InvalidDurationError:
            self.inp_price.setText("—")

    def _selected_date(self) -> date:
        qd = self.date_edit.date()
        return date(qd.year(), qd.month(), qd.day())

    def _collect(self) -> Optional[RegistrationInput]:
        subscriber = self.inp_subscriber.text().strip()
        if len(subscriber) < 2:
            QMessageBox.warning(self, "تنبيه", "يرجى إدخال اسم المشترك.")
            self.inp_subscriber.setFocus()
            return None
        dist_id = self.cmb_distributor.currentData()
        if dist_id is None:
            QMessageBox.warning(
                self, "تنبيه", "يرجى اختيار الموزّع (الحساب المسجل عليه)."
            )
            self.cmb_distributor.setFocus()
            return None
        return RegistrationInput(
            subscriber_name=subscriber,
            duration_months=int(self.cmb_duration.currentData()),
            distributor_id=int(dist_id),
            distributor_name=self.cmb_distributor.currentText(),
            requesting_person=self.inp_requesting.text().strip(),
            documentation_type=self.cmb_doctype.currentData(),
            notes=self.txt_notes.toPlainText().strip(),
            registration_date=self._selected_date(),
            source_message=self.nl_input.toPlainText().strip() or None,
        )

    def check_duplicates(self) -> None:
        name = self.inp_subscriber.text().strip()
        if len(name) < 2:
            self.dup_label.setVisible(False)
            return
        dist_id = self.cmb_distributor.currentData()
        dups = registration_service.find_potential_duplicates(
            name, dist_id, self._selected_date()
        )
        if self._editing_id is not None:
            dups = [d for d in dups if d.id != self._editing_id]
        if dups:
            self.dup_label.setText(
                f"تنبيه: يوجد {len(dups)} تسجيل مشابه (نفس الاسم والموزّع والتاريخ) — "
                "هذا تنبيه فقط ولا يمنع الحفظ."
            )
            self.dup_label.setStyleSheet(
                "background:#FFF4E0; color:#9A6200; border:1px solid #F0D9A8;"
                "border-radius:8px; padding:8px;"
            )
            self.dup_label.setVisible(True)
        else:
            self.dup_label.setVisible(False)

    # -- NL ----------------------------------------------------------------
    def analyze_text(self) -> None:
        text = self.nl_input.toPlainText().strip()
        if not text:
            QMessageBox.information(self, "المساعد النصي", "أدخل نصًا أولاً.")
            return
        known = [(d.id, d.name) for d in distributor_service.list_distributors()]
        result = parsing_service.extract(text, known)

        if result.subscriber_name:
            self.inp_subscriber.setText(result.subscriber_name)
        if result.duration_months:
            idx = self.cmb_duration.findData(result.duration_months)
            if idx >= 0:
                self.cmb_duration.setCurrentIndex(idx)
        if result.distributor_id is not None:
            idx = self.cmb_distributor.findData(result.distributor_id)
            if idx >= 0:
                self.cmb_distributor.setCurrentIndex(idx)
        if result.requesting_person:
            self.inp_requesting.setText(result.requesting_person)
        if result.documentation_type:
            idx = self.cmb_doctype.findData(result.documentation_type)
            if idx >= 0:
                self.cmb_doctype.setCurrentIndex(idx)
        self.update_price()

        lines = [
            f"المشترك: {result.subscriber_name or '—'}",
            f"المدة: {pricing.DURATION_LABELS_AR.get(result.duration_months, '—')}",
            f"الحساب: {result.distributor_name or result.distributor_candidate or '—'}",
            f"بناءً على طلب: {result.requesting_person or '—'}",
        ]
        for w in result.warnings:
            lines.append(f"تنبيه: {w}")
        if result.missing:
            lines.append("حقول ناقصة يجب استكمالها: " + "، ".join(result.missing))
            self.nl_result.setStyleSheet(
                "background:#FDE8E8; color:#9B1C1C; border:1px solid #F3C0C0;"
                "border-radius:8px; padding:10px;"
            )
        else:
            self.nl_result.setStyleSheet(
                "background:#E7F6EE; color:#14532D; border:1px solid #B7E4C7;"
                "border-radius:8px; padding:10px;"
            )
        self.nl_result.setText("\n".join(lines))
        self.nl_result.setVisible(True)

    # -- transient document for preview ------------------------------------
    def _build_transient(self) -> Subscription:
        data = self._collect()
        if data is None:
            raise ValueError("بيانات غير مكتملة")
        dist_name = self.cmb_distributor.currentText()
        if self._editing_id is not None:
            existing = registration_service.get_subscription(self._editing_id)
            doc_number = existing.document_number if existing else registration_service.peek_next_document_number(date.today())
        else:
            doc_number = registration_service.peek_next_document_number(data.registration_date)
        sub = Subscription(
            document_number=doc_number,
            subscriber_name=data.subscriber_name,
            subscription_type="comprehensive",
            duration_months=data.duration_months,
            price=pricing.price_for(data.duration_months),
            distributor_id=data.distributor_id,
            distributor_name=dist_name,
            requesting_person=data.requesting_person,
            notes=data.notes,
            documentation_type=data.documentation_type,
            registration_date=data.registration_date,
        )
        return sub

    def preview(self) -> None:
        try:
            sub = self._build_transient()
        except InvalidDurationError:
            QMessageBox.warning(self, "تنبيه", "مدة الاشتراك غير صالحة.")
            return
        except ValueError:
            return
        try:
            path = document_service.preview_pdf(sub)
        except Exception as exc:  # pragma: no cover
            QMessageBox.critical(self, "خطأ", f"تعذّر إنشاء المعاينة:\n{exc}")
            return
        show_document(self, path, sub.document_number)

    # -- save --------------------------------------------------------------
    def save(self) -> None:
        data = self._collect()
        if data is None:
            return
        dups = registration_service.find_potential_duplicates(
            data.subscriber_name, data.distributor_id, data.registration_date
        )
        if self._editing_id is not None:
            dups = [d for d in dups if d.id != self._editing_id]
        if dups and self._editing_id is None:
            res = QMessageBox.question(
                self,
                "تسجيل مشابه",
                f"يوجد {len(dups)} تسجيل مشابه. هل تريد المتابعة على أي حال؟",
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No,
            )
            if res != QMessageBox.Yes:
                return
        try:
            if self._editing_id is not None:
                sub = registration_service.update_subscription(self._editing_id, data)
            else:
                sub = registration_service.create_subscription(data)
            path = document_service.generate_document(sub)
        except Exception as exc:
            QMessageBox.critical(self, "تعذّر الحفظ", str(exc))
            return

        self.ctx.notify(f"تم حفظ المستند {sub.document_number}")
        self.ctx.refresh_all()
        editing = self._editing_id is not None
        self.reset()
        try:
            show_document(self, path, sub.document_number)
        except Exception:
            pass

    # -- editing / reset ---------------------------------------------------
    def load_subscription(self, subscription_id: int) -> None:
        sub = registration_service.get_subscription(subscription_id)
        if sub is None:
            return
        self._editing_id = subscription_id
        self.header.title.setText(f"تعديل التسجيل {sub.document_number}")
        self.inp_subscriber.setText(sub.subscriber_name)
        idx = self.cmb_duration.findData(sub.duration_months)
        if idx >= 0:
            self.cmb_duration.setCurrentIndex(idx)
        if sub.distributor_id is not None:
            di = self.cmb_distributor.findData(sub.distributor_id)
            if di >= 0:
                self.cmb_distributor.setCurrentIndex(di)
        self.inp_requesting.setText(sub.requesting_person or "")
        di = self.cmb_doctype.findData(sub.documentation_type)
        if di >= 0:
            self.cmb_doctype.setCurrentIndex(di)
        self.date_edit.setDate(
            QDate(sub.registration_date.year, sub.registration_date.month, sub.registration_date.day)
        )
        self.txt_notes.setPlainText(sub.notes or "")
        self.nl_input.setPlainText(sub.source_message or "")
        self.save_btn.setText("حفظ التعديلات")
        self.update_price()

    def reset(self) -> None:
        self._editing_id = None
        self.header.title.setText("تسجيل اشتراك جديد")
        self.inp_subscriber.clear()
        self.cmb_duration.setCurrentIndex(0)
        self.inp_requesting.clear()
        self.cmb_doctype.setCurrentIndex(0)
        self.date_edit.setDate(QDate.currentDate())
        self.txt_notes.clear()
        self.nl_input.clear()
        self.nl_result.setVisible(False)
        self.dup_label.setVisible(False)
        self.cmb_distributor.setCurrentIndex(0)
        self.save_btn.setText("حفظ وإصدار PDF")
        self.update_price()

    def on_show(self) -> None:
        self.refresh_distributors()
        self.update_price()
