const printChecklist = document.querySelector('[data-print-checklist]');

printChecklist.addEventListener('click', () => {
  document.body.classList.add('print-guide-checklist');
  window.print();
});

window.addEventListener('afterprint', () => {
  document.body.classList.remove('print-guide-checklist');
});

printChecklist.hidden = false;
