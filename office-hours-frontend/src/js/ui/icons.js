export function icon(name, label = "") {
  const aria = label ? `role="img" aria-label="${label}"` : `aria-hidden="true"`;
  return `<svg class="icon" ${aria}><use href="#icon-${name}"/></svg>`;
}
