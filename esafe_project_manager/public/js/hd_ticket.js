frappe.ui.form.on('HD Ticket', {
  refresh(frm) {
    if (frm.is_new()) return
    frm.add_custom_button(__('ESAFE handover'), () => {
      window.location.href = '/esafe#/integrations?kind=ticket&source=' + encodeURIComponent(frm.doc.name)
    })
  },
})
