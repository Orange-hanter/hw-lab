// Длинные формулы внутри строк: на узком экране прокручиваются сами, а не расширяют страницу.
window.addEventListener('load', async () => {
  await window.MathJax?.startup?.promise;
  const mark = () => {
    const formulas = [...document.querySelectorAll('main mjx-container:not([display="true"])')];
    formulas.forEach((el) => el.classList.remove('wide-math'));
    formulas
      .filter((el) => el.offsetWidth > el.parentElement.clientWidth && el.parentElement.clientWidth > 0)
      .forEach((el) => el.classList.add('wide-math'));
  };
  mark();
  window.addEventListener('resize', mark);
});
