"""Translation bindings for connection dialog controls.

Keep translation keys with the widgets, never infer identity from display text.
"""
from hpc_gui.core.i18n import t
from hpc_gui.wx_view_support import mnemonic_safe


class ConnectionDialogTranslationMixin:
    def _translated_label(self, constructor, parent, key, **kwargs):
        widget = constructor(parent, label=mnemonic_safe(t(key)), **kwargs)
        self._translation_bindings.append((widget, "SetLabel", key))
        return widget

    def _translated_text(self, widget, setter, key):
        getattr(widget, setter)(t(key))
        self._translation_bindings.append((widget, setter, key))

    def _translated_choice(self, constructor, parent, keys):
        widget = constructor(parent, choices=[t(key) for key in keys])
        self._translation_choices.append((widget, keys))
        return widget

    def _refresh_translated_controls(self):
        for widget, setter, key in self._translation_bindings:
            text = t(key)
            getattr(widget, setter)(mnemonic_safe(text) if setter == "SetLabel" else text)
            if widget in self._wrapped_translation_labels:
                widget.Wrap(self._dip(360))
        for widget, keys in self._translation_choices:
            selected = widget.GetSelection()
            for index, key in enumerate(keys):
                widget.SetString(index, t(key))
            if selected != self._wx.NOT_FOUND:
                widget.SetSelection(selected)
        if self.quota_backend_choice.GetCount():
            self.quota_backend_choice.SetString(0, t("connection.quota_status_unconfigured"))
        selected = self.storage_list.GetSelection()
        self._refresh_storage_list()
        if selected != self._wx.NOT_FOUND and selected < self.storage_list.GetCount():
            self.storage_list.SetSelection(selected)

    def _selected_quota_backend_id(self):
        index = self.quota_backend_choice.GetSelection()
        ids = getattr(self, "_quota_backend_ids", ())
        return ids[index] if 0 <= index < len(ids) else ""
