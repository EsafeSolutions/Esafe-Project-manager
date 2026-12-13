frappe.ui.form.on('CRM Deal', {
  refresh(frm) {
    if (frm.is_new()) return
    frm.add_custom_button(__('ESAFE handover'), () => {
      window.location.href = '/esafe#/integrations?kind=deal&source=' + encodeURIComponent(frm.doc.name)
    })
  },
})
