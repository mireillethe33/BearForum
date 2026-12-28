for (let i = 0; i < 35; i++) {
  const f = document.createElement('span');
  f.className = 'flake'; f.textContent = '❄';
  f.style.cssText = `left:${Math.random()*100}vw;font-size:${8+Math.random()*12}px;opacity:${.4+Math.random()*.5};animation-duration:${7+Math.random()*9}s;animation-delay:-${Math.random()*16}s`;
  document.body.appendChild(f);
}
