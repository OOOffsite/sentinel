(() => {
  'use strict';
  const states = {
    observed: {
      value: 'Sampled working',
      explanation: 'A fresh, supported sample can show working activity for a verified seat. It does not establish whether the agent is coding, testing, or reviewing.',
      identity: 'Verified binding',
      freshness: 'Within configured TTL'
    },
    stale: {
      value: 'Current activity unknown',
      explanation: 'A sample past its freshness limit cannot establish current activity. A previous working state remains historical evidence, not a claim about the present.',
      identity: 'Verified binding',
      freshness: 'Past configured TTL'
    },
    unmapped: {
      value: 'Seat identity unknown',
      explanation: 'An observed node without an authoritative binding stays unmapped. A familiar name, list position, or recent timestamp does not establish which declared seat it belongs to.',
      identity: 'No verified binding',
      freshness: 'Does not establish identity'
    }
  };
  const stateContent = document.querySelector('.state-content');
  document.querySelectorAll('[data-state]').forEach(button => {
    button.addEventListener('click', () => {
      const state = states[button.dataset.state];
      if (!state || !stateContent) return;
      document.querySelectorAll('[data-state]').forEach(other => other.setAttribute('aria-pressed', String(other === button)));
      stateContent.dataset.currentState = button.dataset.state;
      ['value', 'explanation', 'identity', 'freshness'].forEach(key => {
        document.getElementById(`state-${key}`).textContent = state[key];
      });
    });
  });

  document.querySelectorAll('.mobile-nav a').forEach(link => {
    link.addEventListener('click', () => link.closest('details').removeAttribute('open'));
  });
  document.querySelectorAll('.mobile-nav').forEach(menu => {
    menu.addEventListener('keydown', event => {
      if (event.key === 'Escape' && menu.open) {
        menu.open = false;
        menu.querySelector('summary').focus();
      }
    });
  });

  const path = window.location.pathname.replace(/\/$/, '/index.html');
  document.querySelectorAll('.docs-sidebar a').forEach(link => {
    if (new URL(link.href).pathname === path) link.setAttribute('aria-current', 'page');
  });
  const docsNavigation = document.querySelector('.docs-navigation');
  const compactDocs = window.matchMedia('(max-width: 960px)');
  const pageMenu = document.querySelector('.docs-page-menu');
  const contextBar = document.querySelector('.docs-context');
  const syncDocsLayout = () => {
    if (docsNavigation) docsNavigation.open = !compactDocs.matches;
    if (pageMenu) pageMenu.open = false;
  };
  syncDocsLayout();
  compactDocs.addEventListener('change', syncDocsLayout);
  window.matchMedia('(min-width: 1201px)').addEventListener('change', event => {
    if (event.matches && pageMenu) pageMenu.open = false;
  });
  [docsNavigation, pageMenu].filter(Boolean).forEach(menu => {
    menu.addEventListener('keydown', event => {
      if (event.key === 'Escape' && menu.open && (menu === pageMenu || compactDocs.matches)) {
        menu.open = false;
        menu.querySelector('summary').focus();
      }
    });
  });
  document.addEventListener('click', event => {
    if (pageMenu?.open && !pageMenu.contains(event.target)) pageMenu.open = false;
  });

  const sectionLinks = [...document.querySelectorAll('.docs-toc a')];
  const headings = [...new Set(sectionLinks.map(link => document.getElementById(decodeURIComponent(link.hash.slice(1)))).filter(Boolean))];
  const revealCurrentSection = panel => {
    const link = panel?.querySelector('[aria-current="location"]');
    if (!link || !panel.clientHeight) return;
    const item = link.getBoundingClientRect(), bounds = panel.getBoundingClientRect();
    // Scroll only the navigation viewport, never the document or keyboard focus.
    if (item.top < bounds.top + 8) panel.scrollTop += item.top - bounds.top - 8;
    else if (item.bottom > bounds.bottom - 8) panel.scrollTop += item.bottom - bounds.bottom + 8;
  };
  pageMenu?.addEventListener('toggle', () => {
    if (pageMenu.open) revealCurrentSection(pageMenu.querySelector('nav'));
  });
  let activeSection = '';
  let sectionFrame = 0;
  const updateSection = () => {
    sectionFrame = 0;
    const offset = (contextBar?.getBoundingClientRect().bottom || 0) + 24;
    let current = headings[0];
    for (const heading of headings) {
      if (heading.getBoundingClientRect().top <= offset) current = heading;
      else break;
    }
    for (const link of sectionLinks) {
      if (current && decodeURIComponent(link.hash.slice(1)) === current.id) link.setAttribute('aria-current', 'location');
      else link.removeAttribute('aria-current');
    }
    if (current && current.id !== activeSection) {
      activeSection = current.id;
      revealCurrentSection(document.querySelector('.docs-aside'));
    }
  };
  const scheduleSection = () => {
    if (!sectionFrame) sectionFrame = window.requestAnimationFrame(updateSection);
  };
  if (headings.length) {
    window.addEventListener('scroll', scheduleSection, {passive: true});
    window.addEventListener('resize', scheduleSection, {passive: true});
    window.addEventListener('hashchange', scheduleSection);
    window.addEventListener('load', scheduleSection);
    scheduleSection();
  } else {
    document.querySelector('.docs-aside')?.setAttribute('hidden', '');
    pageMenu?.setAttribute('hidden', '');
  }
  for (const link of sectionLinks) {
    link.addEventListener('click', () => {
      if (pageMenu?.contains(link)) pageMenu.open = false;
      const target = document.getElementById(decodeURIComponent(link.hash.slice(1)));
      if (target) {
        target.tabIndex = -1;
        target.focus({preventScroll: true});
      }
    });
  }

  // Keep wide specification tables usable without making every table a tab stop.
  const scrollRegions = [];
  document.querySelectorAll('.prose table').forEach((table, index) => {
    let region = table.parentElement;
    if (!region.classList.contains('table-scroll')) {
      region = document.createElement('div');
      region.className = 'table-scroll';
      table.before(region);
      region.appendChild(table);
    }
    region.setAttribute('role', 'region');
    region.setAttribute('aria-label', `Reference table ${index + 1}`);
    scrollRegions.push(region);
  });
  const syncScrollRegions = () => scrollRegions.forEach(region => {
    const overflowing = region.scrollWidth > region.clientWidth + 1;
    if (overflowing) region.tabIndex = 0;
    else region.removeAttribute('tabindex');
  });
  document.querySelectorAll('.prose pre').forEach(pre => {
    const code = pre.querySelector('code');
    if (!code) return;
    const language = [...code.classList].find(name => name.startsWith('language-'))?.slice(9);
    pre.setAttribute('role', 'region');
    pre.setAttribute('aria-label', language ? `${language} code example` : 'Code example');
    scrollRegions.push(pre);
    if (language) {
      const label = document.createElement('span');
      label.className = 'code-language';
      label.textContent = language;
      label.setAttribute('aria-hidden', 'true');
      pre.appendChild(label);
    }
    if (!navigator.clipboard || !window.isSecureContext) return;
    const button = document.createElement('button');
    button.type = 'button';
    button.className = 'copy-button';
    button.textContent = 'Copy';
    button.setAttribute('aria-label', 'Copy code example');
    button.addEventListener('click', async () => {
      try {
        await navigator.clipboard.writeText(code.textContent);
        button.textContent = 'Copied';
        button.setAttribute('aria-label', 'Code example copied');
      } catch {
        button.textContent = 'Select to copy';
        button.setAttribute('aria-label', 'Clipboard unavailable; select the code to copy');
      }
      window.setTimeout(() => {
        button.textContent = 'Copy';
        button.setAttribute('aria-label', 'Copy code example');
      }, 2000);
    });
    pre.appendChild(button);
  });
  if (scrollRegions.length) {
    const observer = new ResizeObserver(syncScrollRegions);
    scrollRegions.forEach(region => observer.observe(region));
    syncScrollRegions();
  }
})();
