/* ============================================================
   ИВЛЕВА — clinic website interactions
   Vanilla JS, no dependencies.
   ============================================================ */

(function () {
  "use strict";

  const $ = (sel, ctx = document) => ctx.querySelector(sel);
  const $$ = (sel, ctx = document) => Array.from(ctx.querySelectorAll(sel));
  const prefersReduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  /* ------------------------------------------------------------
     Header
     ------------------------------------------------------------ */
  const header = $(".site-header");
  const headerMark = header ? $(".brand__mark", header) : null;
  const headerWord = header ? $(".brand__word", header) : null;
  const headerLogo = {
    mark: headerMark ? headerMark.getAttribute("src") : "",
    word: headerWord ? headerWord.getAttribute("src") : "",
    markGold: "assets/img/logo-mark-gold.svg",
    wordGold: "assets/img/logo-word-gold.svg",
  };
  let headerOnDark = false;

  const parseColor = (value) => {
    const match = String(value || "").match(/rgba?\(([^)]+)\)/);
    if (!match) return null;
    const parts = match[1].split(/[,\s/]+/).filter(Boolean).map(Number);
    if (parts.length < 3 || parts.some((n) => Number.isNaN(n))) return null;
    return {
      r: parts[0],
      g: parts[1],
      b: parts[2],
      a: parts.length > 3 ? parts[3] : 1,
    };
  };

  const isDarkColor = (value) => {
    const color = parseColor(value);
    if (!color || color.a < 0.5) return false;
    const luminance = (0.2126 * color.r + 0.7152 * color.g + 0.0722 * color.b) / 255;
    return luminance < 0.38;
  };

  const isDarkBackdrop = (el) => {
    let node = el;
    while (node && node.nodeType === 1 && node !== document.documentElement) {
      const bgValue = getComputedStyle(node).backgroundColor;
      const bg = parseColor(bgValue);
      if (bg && bg.a >= 0.5) return isDarkColor(bgValue);
      node = node.parentElement;
    }
    return false;
  };

  const setHeaderOnDark = (onDark) => {
    if (!header) return;
    if (onDark === headerOnDark && header.classList.contains("is-on-dark") === onDark) return;
    headerOnDark = onDark;
    header.classList.toggle("is-on-dark", onDark);
    if (headerMark && headerLogo.mark) {
      headerMark.src = onDark ? headerLogo.markGold : headerLogo.mark;
    }
    if (headerWord && headerLogo.word) {
      headerWord.src = onDark ? headerLogo.wordGold : headerLogo.word;
    }
  };

  if (header) {
    [headerLogo.markGold, headerLogo.wordGold].forEach((src) => {
      const preload = new Image();
      preload.src = src;
    });
  }

  const updateHeaderTheme = () => {
    if (!header) return;
    const rect = header.getBoundingClientRect();
    const y = rect.top + rect.height / 2;
    if (y < 0 || y > window.innerHeight) {
      setHeaderOnDark(false);
      return;
    }
    const sampleXs = [0.12, 0.37, 0.63, 0.88];
    let measured = 0;
    let dark = 0;
    sampleXs.forEach((ratio) => {
      const stack = document.elementsFromPoint(window.innerWidth * ratio, y);
      const target = stack.find(
        (el) =>
          !el.closest(
            ".site-header, .mobile-nav, .modal, .cookie, .floating-cta, .marquee"
          )
      );
      if (!target) return;
      measured++;
      if (isDarkBackdrop(target)) dark++;
    });
    setHeaderOnDark(measured > 0 && dark > measured / 2);
  };

  let headerThemeFrame = 0;
  const scheduleHeaderTheme = () => {
    if (headerThemeFrame) return;
    headerThemeFrame = requestAnimationFrame(() => {
      headerThemeFrame = 0;
      updateHeaderTheme();
    });
  };

  const onScroll = () => {
    if (!header) return;
    header.classList.toggle("is-scrolled", window.scrollY > 12);
    scheduleHeaderTheme();
    const progress = $("#read-progress");
    if (progress) {
      const h = document.documentElement.scrollHeight - window.innerHeight;
      progress.style.width = h > 0 ? Math.min(100, (window.scrollY / h) * 100) + "%" : "0%";
    }
  };
  window.addEventListener("scroll", onScroll, { passive: true });
  window.addEventListener("resize", scheduleHeaderTheme);
  window.addEventListener("load", scheduleHeaderTheme);
  onScroll();
  updateHeaderTheme();

  /* Active navigation item */
  const currentPage = document.body.dataset.page;
  if (currentPage) {
    $$(".nav__link[data-page]").forEach((link) => {
      if (link.dataset.page !== currentPage) return;
      const item = link.closest(".nav__item");
      if (item) item.classList.add("is-active");
      link.setAttribute("aria-current", "page");
    });
  }

  /* ------------------------------------------------------------
     Mobile navigation
     ------------------------------------------------------------ */
  const mobileNav = $("#mobile-nav");
  const openMobile = () => {
    if (!mobileNav) return;
    mobileNav.classList.add("is-open");
    document.body.classList.add("is-locked");
    mobileNav.setAttribute("aria-hidden", "false");
  };
  const closeMobile = () => {
    if (!mobileNav) return;
    mobileNav.classList.remove("is-open");
    document.body.classList.remove("is-locked");
    mobileNav.setAttribute("aria-hidden", "true");
  };
  $$("[data-open-menu]").forEach((b) => b.addEventListener("click", openMobile));
  $$("[data-close-menu]").forEach((b) => b.addEventListener("click", closeMobile));
  if (mobileNav) {
    $$("a", mobileNav).forEach((link) => link.addEventListener("click", closeMobile));
  }

  /* Mobile submenu */
  $$("[data-mobile-toggle]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const target = document.getElementById(btn.getAttribute("aria-controls"));
      const expanded = btn.getAttribute("aria-expanded") === "true";
      btn.setAttribute("aria-expanded", String(!expanded));
      if (target) target.hidden = expanded;
    });
  });

  /* ------------------------------------------------------------
     Reveal on scroll
     ------------------------------------------------------------ */
  const revealEls = $$("[data-reveal]");
  if (revealEls.length) {
    if (prefersReduced || !("IntersectionObserver" in window)) {
      revealEls.forEach((el) => el.classList.add("is-visible"));
    } else {
      const io = new IntersectionObserver(
        (entries) => {
          entries.forEach((entry) => {
            if (entry.isIntersecting) {
              entry.target.classList.add("is-visible");
              io.unobserve(entry.target);
            }
          });
        },
        { threshold: 0.12, rootMargin: "0px 0px -6% 0px" }
      );
      revealEls.forEach((el) => io.observe(el));
    }
  }

  /* ------------------------------------------------------------
     Smooth anchors with sticky header offset
     ------------------------------------------------------------ */
  $$('a[href^="#"]').forEach((link) => {
    link.addEventListener("click", (e) => {
      const id = link.getAttribute("href");
      if (!id || id === "#") return;
      const target = document.querySelector(id);
      if (!target) return;
      e.preventDefault();
      const headerOffset = (header ? header.getBoundingClientRect().height : 92) + 18;
      const top = target.getBoundingClientRect().top + window.scrollY - headerOffset;
      window.scrollTo({ top, behavior: prefersReduced ? "auto" : "smooth" });
      closeMobile();
    });
  });

  // Cross-page anchors can land before lazy images above them are loaded.
  // Re-align the target after the page and fonts have settled.
  const alignHash = () => {
    if (!location.hash) return;
    let target = null;
    try {
      target = document.querySelector(decodeURIComponent(location.hash));
    } catch {
      target = null;
    }
    if (!target) return;
    const headerOffset = (header ? header.getBoundingClientRect().height : 92) + 18;
    const top = target.getBoundingClientRect().top + window.scrollY - headerOffset;
    window.scrollTo({ top: Math.max(0, top), behavior: "auto" });
  };

  if (location.hash) {
    let hashInteracted = false;
    const markHashInteraction = () => {
      hashInteracted = true;
    };
    ["wheel", "touchstart", "pointerdown", "keydown"].forEach((eventName) => {
      window.addEventListener(eventName, markHashInteraction, {
        passive: true,
        once: true,
      });
    });
    const alignHashIfIdle = () => {
      if (!hashInteracted) alignHash();
    };
    window.addEventListener("load", () => {
      alignHashIfIdle();
      setTimeout(alignHashIfIdle, 300);
      setTimeout(alignHashIfIdle, 900);
      setTimeout(alignHashIfIdle, 2000);
    });
  }

  /* ------------------------------------------------------------
     Hero parallax
     ------------------------------------------------------------ */
  const heroVisual = $(".hero__visual");
  if (heroVisual && !prefersReduced && window.matchMedia("(pointer: fine)").matches) {
    const hero = $(".hero");
    hero.addEventListener("mousemove", (e) => {
      const r = hero.getBoundingClientRect();
      const x = (e.clientX - r.left) / r.width - 0.5;
      const y = (e.clientY - r.top) / r.height - 0.5;
      heroVisual.style.transform = `translate3d(${x * -10}px, ${y * -8}px, 0)`;
    });
    hero.addEventListener("mouseleave", () => {
      heroVisual.style.transform = "translate3d(0,0,0)";
    });
  }

  /* ------------------------------------------------------------
     Concerns selector
     ------------------------------------------------------------ */
  const concernData = {
    dull: {
      tag: "Рекомендуем",
      title: "Сияние и ровный тон",
      text: "Когда кожа выглядит уставшей, ей не всегда нужны агрессивные процедуры. Часто достаточно вернуть ей кислород, влагу и свет — мягко и последовательно.",
      list: ["Фототерапия Revixan Quatro", "Уход Sothys по типу кожи", "Домашний уход, который работает"],
      meta: [
        ["Формат", "20–30 минут"],
        ["Курс", "5–10 процедур"],
        ["Реабилитация", "нет"],
      ],
      price: "Стоимость — на консультации",
      link: "revixan.html",
      img: "assets/img/portrait-soft.jpg",
    },
    pigment: {
      tag: "Аппаратная методика",
      title: "Пигментация под контролем",
      text: "Пятна не любят спешки. Мы сначала разбираемся, почему они появились, а затем подбираем протокол: BBL Hero работает с цветом и сосудами, уход — с барьером кожи.",
      list: ["BBL Hero (Sciton, США)", "Защита от UV и видимого света", "Курс с интервалом 3–4 недели"],
      meta: [
        ["Формат", "30–40 минут"],
        ["Курс", "3–5 процедур"],
        ["Реабилитация", "1–2 дня"],
      ],
      price: "Стоимость — на консультации",
      link: "bbl-hero.html",
      img: "assets/img/portrait-close.jpg",
    },
    wrinkles: {
      tag: "Комплексный подход",
      title: "Возрастные изменения",
      text: "Работаем не с отдельной морщиной, а с качеством кожи: плотность, упругость, hydration. Сочетаем аппаратные методики и инъекции только там, где это действительно нужно.",
      list: ["Sylfirm X — плотность и овал", "Биоревитализация — качество кожи", "Ботулинотерапия — мимические морщины"],
      meta: [
        ["Формат", "40–60 минут"],
        ["Курс", "3–4 процедуры"],
        ["Реабилитация", "1–3 дня"],
      ],
      price: "от 17 000 ₽",
      link: "sylfirm-x.html",
      img: "assets/img/portrait-warm.jpg",
    },
    oval: {
      tag: "Лифтинг",
      title: "Овал и брыли",
      text: "Гравитация не отменяется, но с ней можно договориться. Игольчатый RF запускает синтез коллагена в глубоких слоях — без операции и «натянутого» лица.",
      list: ["Sylfirm X — лицо, шея, декольте", "Массаж лица как поддержка"],
      meta: [
        ["Формат", "40–60 минут"],
        ["Курс", "3–4 процедуры"],
        ["Реабилитация", "1–3 дня"],
      ],
      price: "от 41 000 ₽",
      link: "sylfirm-x.html",
      img: "assets/img/portrait-soft.jpg",
    },
    acne: {
      tag: "Дерматокосметология",
      title: "Акне и расширенные поры",
      text: "Сначала снимаем воспаление, затем работаем с постакне и текстурой. Без обещаний «за один раз» — с понятным планом и домашней поддержкой.",
      list: ["Revixan Quatro — синий свет", "Уходы с себорегуляцией", "Пилинги по показаниям"],
      meta: [
        ["Формат", "30–50 минут"],
        ["Курс", "5–10 процедур"],
        ["Реабилитация", "зависит от методики"],
      ],
      price: "Стоимость — на консультации",
      link: "revixan.html",
      img: "assets/img/revixan-redlight.jpg?v=20261219c",
    },
    vessels: {
      tag: "Сосуды",
      title: "Купероз и покраснения",
      text: "Сосудистая сетка требует деликатного протокола. BBL Hero точечно работает с гемоглобином, а Revixan помогает укрепить стенки капилляров.",
      list: ["BBL Hero — сосудистые элементы", "Revixan Quatro — восстановление", "Уход без агрессивных кислот"],
      meta: [
        ["Формат", "30–40 минут"],
        ["Курс", "3–5 процедур"],
        ["Реабилитация", "1–2 дня"],
      ],
      price: "Стоимость — на консультации",
      link: "bbl-hero.html",
      img: "assets/img/portrait-close.jpg",
    },
    dry: {
      tag: "Инъекции",
      title: "Сухость и обезвоженность",
      text: "Крем не всегда решает проблему, если нарушен барьер. Биоревитализация возвращает коже воду изнутри, а уход помогает удержать результат.",
      list: ["Jalupro HMW, Profhilo, Plinest", "Мезотерапия NCTF 135 NA", "Уход Sothys для барьера"],
      meta: [
        ["Формат", "30–45 минут"],
        ["Курс", "2–4 процедуры"],
        ["Реабилитация", "1–2 дня"],
      ],
      price: "от 17 000 ₽",
      link: "injections.html",
      img: "assets/img/portrait-warm.jpg",
    },
  };

  const concernButtons = $$(".concern-btn");
  const concernPanel = $(".concern-panel");
  if (concernButtons.length && concernPanel) {
    const updateConcern = (key) => {
      const data = concernData[key];
      if (!data) return;
      concernButtons.forEach((b) => b.classList.toggle("is-active", b.dataset.concern === key));
      const set = (sel, value) => {
        const el = $(sel, concernPanel);
        if (el) el.textContent = value;
      };
      set(".concern-panel__tag", data.tag);
      set(".concern-panel__title", data.title);
      set(".concern-panel__text", data.text);
      set(".concern-panel__price", data.price);
      const list = $(".concern-panel__list", concernPanel);
      if (list) {
        list.innerHTML = data.list
          .map(
            (item) =>
              `<li><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6"><path d="M20 6 9 17l-5-5"/></svg>${item}</li>`
          )
          .join("");
      }
      const meta = $(".concern-panel__meta", concernPanel);
      if (meta) {
        meta.innerHTML = data.meta
          .map(
            ([label, value]) =>
              `<div><strong>${label}</strong>${value}</div>`
          )
          .join("");
      }
      const link = $(".concern-panel__link", concernPanel);
      if (link) link.href = data.link;
      const index = String(
        concernButtons.findIndex((b) => b.dataset.concern === key) + 1
      ).padStart(2, "0");
      concernPanel.dataset.index = index;
      set(".concern-panel__aside-index", index);
    };

    concernButtons.forEach((btn) => {
      btn.addEventListener("click", () => updateConcern(btn.dataset.concern));
    });
    updateConcern("pigment");
  }

  /* ------------------------------------------------------------
     Technology tabs
     ------------------------------------------------------------ */
  const techData = {
    bbl: {
      name: "BBL Hero",
      country: "Sciton, США",
      img: "assets/img/equipment-1.jpg",
      alt: "Аппарат BBL Hero в клинике Ивлева",
      desc: "Широкополосный свет нового поколения. Работает с пигментом, сосудами и качеством кожи — без инъекций и длительной реабилитации.",
      bullets: [
        "Пигментные пятна, веснушки, фотостарение",
        "Сосудистые звёздочки и покраснения",
        "Тусклый тон, расширенные поры, акне",
      ],
      price: "от 25 000 ₽",
      note: "лицо; курс 3–5 процедур",
      link: "bbl-hero.html",
    },
    sylfirm: {
      name: "Sylfirm X",
      country: "Корея",
      img: "assets/img/equipment-2.jpg",
      alt: "Аппарат Sylfirm X в клинике Ивлева",
      desc: "Микроигольчатый RF с двумя режимами воздействия. Самый деликатный способ вернуть плотность кожи и улучшить овал.",
      bullets: [
        "Овал лица, брыли, второй подбородок",
        "Поры, рубцы постакне, текстура",
        "Пигментация, купероз, деликатные зоны",
      ],
      price: "41 000 ₽",
      note: "лицо; курс 3–4 процедуры",
      link: "sylfirm-x.html",
    },
    hydratouch: {
      name: "HydraTouch H2",
      country: "Eunsung Global, Корея",
      img: "assets/img/hydratouch-hero.jpg?v=20261227a",
      alt: "Аппарат HydraTouch H2 в клинике Ивлева",
      desc: "Водородный гидропилинг и ещё пять методик: очищение, дермабразия, миолифтинг, электропорация и охлаждающая маска.",
      bullets: [
        "Очищение пор, увлажнение, H₂-терапия",
        "Тон, текстура, поры и комедоны",
        "Лицо, шея, декольте, тело и кожа головы",
      ],
      price: "Курс 4–6 процедур",
      note: "Стоимость — на консультации",
      link: "hydratouch-h2.html",
    },
    revixan: {
      name: "Revixan Quatro",
      country: "Россия",
      img: "assets/img/revixan-redlight.jpg?v=20261219c",
      alt: "Аппарат Revixan Quatro в клинике Ивлева",
      desc: "Четыре длины волны света: 400, 633, 660 и 850 нм. Мягко снимает воспаление, ускоряет восстановление и возвращает сияние.",
      bullets: [
        "Акне, воспаления, чувствительность",
        "Тусклость, купероз, реабилитация",
        "Процедура без боли и реабилитации",
      ],
      price: "от 3 000 ₽",
      note: "1 зона; курс 5–10 процедур",
      link: "revixan.html",
    },
  };

  const techTabs = $$(".tech-tab");
  const techPanel = $(".tech-panel");
  if (techTabs.length && techPanel) {
    const updateTech = (key) => {
      const data = techData[key];
      if (!data) return;
      techTabs.forEach((t) => t.classList.toggle("is-active", t.dataset.tech === key));
      const img = $(".tech-panel__media img", techPanel);
      if (img) {
        img.style.opacity = "0";
        setTimeout(() => {
          img.src = data.img;
          img.alt = data.alt;
          img.style.opacity = "1";
        }, 120);
      }
      const set = (sel, value) => {
        const el = $(sel, techPanel);
        if (el) el.textContent = value;
      };
      set(".tech-panel__name", data.name);
      set(".tech-panel__country", data.country);
      set(".tech-panel__desc", data.desc);
      set(".tech-panel__price strong", data.price);
      set(".tech-panel__price span", data.note);
      const list = $(".tech-panel__list", techPanel);
      if (list) {
        list.innerHTML = data.bullets
          .map(
            (item) =>
              `<li><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6"><path d="M20 6 9 17l-5-5"/></svg>${item}</li>`
          )
          .join("");
      }
      const link = $(".tech-panel__link", techPanel);
      if (link) link.href = data.link;
      const mediaLink = $(".tech-panel__media", techPanel);
      if (mediaLink) {
        mediaLink.href = data.link;
        mediaLink.setAttribute("aria-label", `Подробнее о ${data.name}`);
      }
      const label = $(".tech-panel__label", techPanel);
      if (label) label.textContent = data.name;
    };
    techTabs.forEach((tab) => tab.addEventListener("click", () => updateTech(tab.dataset.tech)));
    updateTech("sylfirm");
  }

  /* ------------------------------------------------------------
     Gallery: automatic endless loop (moves left)
     ------------------------------------------------------------ */
  const gallery = $(".gallery");
  if (gallery) {
    const galleryItems = $$(".gallery__item", gallery);
    if (galleryItems.length) {
      const loopFragment = document.createDocumentFragment();
      galleryItems.forEach((item) => {
        const clone = item.cloneNode(true);
        clone.setAttribute("aria-hidden", "true");
        const video = $("video", clone);
        if (video) {
          const poster = video.getAttribute("poster");
          const posterImg = document.createElement("img");
          if (poster) posterImg.src = poster;
          posterImg.alt = "";
          posterImg.loading = "eager";
          posterImg.decoding = "async";
          video.replaceWith(posterImg);
        }
        $$("img", clone).forEach((img) => {
          img.alt = "";
          img.loading = "eager";
          img.decoding = "async";
        });
        loopFragment.appendChild(clone);
      });
      gallery.appendChild(loopFragment);

      const AUTO_SPEED = 42; // px per second
      let period = 0;
      let lastTime = 0;
      let isHovering = false;
      let isFocused = false;
      let isPointerDown = false;
      let resumeAt = 0;
      let inView = !("IntersectionObserver" in window);
      let tween = null;

      const normalized = (value) => {
        if (!period) return 0;
        return ((value % period) + period) % period;
      };

      const getPeriod = () => {
        const styles = getComputedStyle(gallery);
        const gap = parseFloat(styles.columnGap || styles.gap) || 0;
        const widths = galleryItems.reduce(
          (sum, item) => sum + item.getBoundingClientRect().width,
          0
        );
        return Math.round(widths + gap * galleryItems.length);
      };

      const updatePeriod = () => {
        const nextPeriod = getPeriod();
        if (nextPeriod > 0) period = nextPeriod;
        if (period > 0 && gallery.scrollLeft >= period) {
          gallery.scrollLeft = gallery.scrollLeft % period;
        }
      };
      updatePeriod();
      window.addEventListener("resize", updatePeriod, { passive: true });
      if ("ResizeObserver" in window) {
        new ResizeObserver(updatePeriod).observe(gallery);
      }
      if (document.fonts && document.fonts.ready) {
        document.fonts.ready.then(updatePeriod).catch(() => {});
      }

      gallery.addEventListener(
        "scroll",
        () => {
          if (period > 0 && gallery.scrollLeft >= period) {
            gallery.scrollLeft = gallery.scrollLeft % period;
          }
        },
        { passive: true }
      );

      gallery.addEventListener("pointerenter", (e) => {
        if (e.pointerType === "mouse") isHovering = true;
      });
      gallery.addEventListener("pointerleave", (e) => {
        if (e.pointerType === "mouse") isHovering = false;
      });
      gallery.addEventListener("focusin", () => {
        isFocused = true;
      });
      gallery.addEventListener("focusout", () => {
        requestAnimationFrame(() => {
          isFocused = gallery.contains(document.activeElement);
        });
      });
      gallery.addEventListener("pointerdown", (e) => {
        if (e.pointerType === "mouse" && e.button !== 0) return;
        isPointerDown = true;
        tween = null;
      });
      const endPointer = () => {
        if (!isPointerDown) return;
        isPointerDown = false;
        resumeAt = performance.now() + 900;
      };
      window.addEventListener("pointerup", endPointer, { passive: true });
      window.addEventListener("pointercancel", endPointer, { passive: true });

      if ("IntersectionObserver" in window) {
        new IntersectionObserver(
          (entries) => {
            entries.forEach((entry) => {
              inView = entry.isIntersecting;
            });
          },
          { threshold: 0.05 }
        ).observe(gallery);
      }

      const easeOutCubic = (t) => 1 - Math.pow(1 - t, 3);
      const startTween = (direction) => {
        if (!period) updatePeriod();
        if (!period) return;
        const step = Math.max(260, Math.min(360, gallery.clientWidth * 0.72));
        const start = gallery.scrollLeft;
        const delta = direction * step;
        const duration = prefersReduced ? 1 : 520;
        tween = {
          start,
          delta,
          startTime: performance.now(),
          duration,
          target: normalized(start + delta),
        };
        resumeAt = performance.now() + duration + 700;
      };
      $$("[data-gallery-prev]").forEach((btn) =>
        btn.addEventListener("click", () => startTween(-1))
      );
      $$("[data-gallery-next]").forEach((btn) =>
        btn.addEventListener("click", () => startTween(1))
      );

      const canAuto = (now) =>
        !prefersReduced &&
        inView &&
        period > 0 &&
        !isHovering &&
        !isFocused &&
        !isPointerDown &&
        now >= resumeAt;

      const tick = (now) => {
        if (!lastTime) lastTime = now;
        const dt = Math.min(now - lastTime, 50);
        lastTime = now;
        if (!period) updatePeriod();
        if (period > 0) {
          if (tween) {
            const progress = Math.min(1, (now - tween.startTime) / tween.duration);
            const value = tween.start + tween.delta * easeOutCubic(progress);
            gallery.scrollLeft = normalized(value);
            if (progress >= 1) {
              gallery.scrollLeft = tween.target;
              tween = null;
            }
          } else if (canAuto(now)) {
            let next = gallery.scrollLeft + (AUTO_SPEED * dt) / 1000;
            if (next >= period) next -= period;
            gallery.scrollLeft = next;
          }
        } else if (tween) {
          tween = null;
        }
        requestAnimationFrame(tick);
      };
      requestAnimationFrame(tick);
    }
  }

  /* ------------------------------------------------------------
     FAQ
     ------------------------------------------------------------ */
  $$(".faq-item").forEach((item) => {
    const btn = $(".faq-item__btn", item);
    if (!btn) return;
    btn.addEventListener("click", () => {
      const isOpen = item.classList.contains("is-open");
      $$(".faq-item").forEach((other) => {
        other.classList.remove("is-open");
        const b = $(".faq-item__btn", other);
        if (b) b.setAttribute("aria-expanded", "false");
      });
      if (!isOpen) {
        item.classList.add("is-open");
        btn.setAttribute("aria-expanded", "true");
      }
    });
  });

  /* ------------------------------------------------------------
     Modal helpers
     ------------------------------------------------------------ */
  let lastFocused = null;

  const openModal = (modal) => {
    if (!modal) return;
    lastFocused = document.activeElement;
    modal.classList.add("is-open");
    modal.setAttribute("aria-hidden", "false");
    document.body.classList.add("is-locked");
    const focusable = $("input, select, textarea, button, a", modal);
    if (focusable) setTimeout(() => focusable.focus(), 180);
  };

  const closeModal = (modal) => {
    if (!modal) return;
    modal.classList.remove("is-open");
    modal.setAttribute("aria-hidden", "true");
    document.body.classList.remove("is-locked");
    if (lastFocused) lastFocused.focus();
  };

  $$("[data-close-modal]").forEach((btn) => {
    btn.addEventListener("click", () => closeModal(btn.closest(".modal")));
  });

  $$(".modal").forEach((modal) => {
    modal.addEventListener("click", (e) => {
      if (e.target === modal) closeModal(modal);
    });
  });

  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") {
      $$(".modal.is-open").forEach(closeModal);
      closeMobile();
    }
  });

  /* ------------------------------------------------------------
     Site search
     ------------------------------------------------------------ */
  const searchModal = $("#search-modal");
  if (searchModal) {
    const searchInput = $("#site-search", searchModal);
    const searchResults = $("[data-search-results]", searchModal);
    const initialSearchMarkup = searchResults ? searchResults.innerHTML : "";
    let searchIndex = null;
    let searchLoading = null;
    let searchFailed = false;

    const normalizeSearch = (value) =>
      String(value || "")
        .toLowerCase()
        .replace(/ё/g, "е")
        .replace(/\s+/g, " ")
        .trim();

    const loadSearchIndex = () => {
      if (searchIndex) return Promise.resolve(searchIndex);
      if (searchLoading) return searchLoading;
      searchFailed = false;
      searchLoading = fetch("assets/data/search-index.json", { cache: "no-cache" })
        .then((response) => {
          if (!response.ok) throw new Error("search-index");
          return response.json();
        })
        .then((data) => {
          searchIndex = Array.isArray(data) ? data : [];
          return searchIndex;
        })
        .catch(() => {
          searchFailed = true;
          searchIndex = [];
          return searchIndex;
        })
        .finally(() => {
          searchLoading = null;
        });
      return searchLoading;
    };

    const emptySearchMarkup = `
      <div class="search-empty">
        <span class="search-empty__mark" aria-hidden="true">✳</span>
        <h3>Ничего не нашлось — и это не страшно</h3>
        <p>Попробуйте другое слово: например, «Sylfirm», «чистка» или «цены». А если хотите, врач поможет выбрать процедуру на консультации.</p>
        <a class="btn btn--sm" href="contacts.html">Записаться на консультацию</a>
      </div>
    `;

    const failedSearchMarkup = `
      <div class="search-empty">
        <span class="search-empty__mark" aria-hidden="true">✳</span>
        <h3>Поиск пока не отвечает</h3>
        <p>Попробуйте обновить страницу или позвоните нам — администратор подскажет нужную процедуру и ответит на вопросы.</p>
        <a class="btn btn--sm" href="tel:+73512163515">+7 (351) 216-35-15</a>
        <a class="btn btn--ghost btn--sm" href="tel:+79624853515">+7 (962) 485-35-15</a>
      </div>
    `;

    const renderSearch = () => {
      if (!searchResults || !searchInput) return;
      const query = normalizeSearch(searchInput.value);
      if (!query) {
        searchResults.innerHTML = initialSearchMarkup;
        return;
      }
      if (!searchIndex) {
        searchResults.innerHTML = '<div class="search-status">Загружаем поиск…</div>';
        loadSearchIndex().then(renderSearch);
        return;
      }

      const tokens = query.split(" ").filter(Boolean);
      const matches = [];
      searchIndex.forEach((item) => {
        const title = normalizeSearch(item.title);
        const category = normalizeSearch(item.category);
        const description = normalizeSearch(item.description);
        const keywords = normalizeSearch(item.keywords);
        const haystack = `${title} ${category} ${description} ${keywords}`;
        if (!tokens.every((token) => haystack.includes(token))) return;

        let score = 0;
        if (title === query) score += 100;
        else if (title.startsWith(query)) score += 60;
        else if (title.includes(query)) score += 40;
        tokens.forEach((token) => {
          if (title.includes(token)) score += 10;
          if (category.includes(token)) score += 4;
          if (description.includes(token)) score += 2;
        });
        matches.push({ item, score });
      });

      if (!matches.length) {
        searchResults.innerHTML = searchFailed ? failedSearchMarkup : emptySearchMarkup;
        return;
      }

      matches.sort(
        (a, b) =>
          b.score - a.score ||
          String(a.item.title).localeCompare(String(b.item.title), "ru")
      );

      const fragment = document.createDocumentFragment();
      const meta = document.createElement("div");
      meta.className = "search-results__meta";
      meta.textContent = `Найдено: ${matches.length}`;
      fragment.appendChild(meta);

      matches.slice(0, 14).forEach(({ item }) => {
        const link = document.createElement("a");
        link.className = "search-result";
        link.href = item.url;
        const category = document.createElement("span");
        category.className = "search-result__cat";
        category.textContent = item.category || "Раздел";
        const title = document.createElement("strong");
        title.className = "search-result__title";
        title.textContent = item.title || "";
        const description = document.createElement("span");
        description.className = "search-result__desc";
        description.textContent = item.description || "";
        link.append(category, title, description);
        fragment.appendChild(link);
      });

      searchResults.innerHTML = "";
      searchResults.appendChild(fragment);
    };

    const openSearch = () => {
      openModal(searchModal);
      setTimeout(() => searchInput?.focus(), 220);
      if (!searchIndex) {
        loadSearchIndex().then(renderSearch);
      } else {
        renderSearch();
      }
    };

    $$("[data-open-search]").forEach((btn) => {
      btn.addEventListener("click", (e) => {
        e.preventDefault();
        openSearch();
      });
    });

    searchInput?.addEventListener("input", renderSearch);

    searchResults?.addEventListener("click", (e) => {
      const suggestion = e.target.closest("[data-search-query]");
      if (suggestion && searchInput) {
        searchInput.value = suggestion.dataset.searchQuery || "";
        searchInput.dispatchEvent(new Event("input", { bubbles: true }));
        searchInput.focus();
        return;
      }
      if (e.target.closest(".search-result")) {
        closeModal(searchModal);
      }
    });
  }

  /* ------------------------------------------------------------
     Booking modal
     ------------------------------------------------------------ */
  const bookingModal = $("#booking-modal");
  const bookingService = $("#booking-service");
  $$("[data-open-booking]").forEach((btn) => {
    btn.addEventListener("click", (e) => {
      e.preventDefault();
      if (bookingModal) {
        const service = btn.dataset.service;
        if (service && bookingService) {
          const option = Array.from(bookingService.options).find((o) => o.value === service);
          if (option) bookingService.value = service;
        }
        openModal(bookingModal);
      }
    });
  });

  /* ------------------------------------------------------------
     Quiz
     ------------------------------------------------------------ */
  const quizModal = $("#quiz-modal");
  const quizState = { zone: "", concern: "", age: "" };
  const quizSteps = $$(".quiz__step");
  const quizDots = $$(".quiz__dot");
  const quizResult = $(".quiz__result");
  const quizConcernOptions = $("[data-quiz-concern-options]");
  const quizCard = quizModal ? $(".modal__card", quizModal) : null;
  let quizIndex = 0;

  const quizIcons = {
    pigment:
      '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5"><circle cx="12" cy="12" r="8"/><path d="M9 9h.01M15 9h.01M9 15h.01M15 15h.01"/></svg>',
    dull:
      '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5"><circle cx="12" cy="12" r="4"/><path d="M12 2v2m0 16v2M2 12h2m16 0h2M5 5l1.5 1.5M17.5 17.5 19 19M19 5l-1.5 1.5M6.5 17.5 5 19"/></svg>',
    wrinkles:
      '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5"><path d="M4 8c3-2 5 2 8 0s5 2 8 0M4 13c3-2 5 2 8 0s5 2 8 0M4 18c3-2 5 2 8 0s5 2 8 0"/></svg>',
    oval:
      '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5"><path d="M7 4c-2 3-2 13 5 16 7-3 7-13 5-16"/><path d="M9 9h6"/></svg>',
    acne:
      '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5"><circle cx="12" cy="12" r="8"/><circle cx="9" cy="10" r=".6" fill="currentColor"/><circle cx="15" cy="9" r=".6" fill="currentColor"/><circle cx="13" cy="15" r=".6" fill="currentColor"/></svg>',
    vessels:
      '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5"><path d="M12 3v18M12 8l-4-3m4 7 4-3m-4 7-4-3"/></svg>',
    dry:
      '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5"><path d="M12 3s6 6.5 6 11a6 6 0 0 1-12 0c0-4.5 6-11 6-11Z"/></svg>',
    density:
      '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5"><path d="M4 7c3-2 5 2 8 0s5 2 8 0M4 12c3-2 5 2 8 0s5 2 8 0M4 17c3-2 5 2 8 0s5 2 8 0"/><path d="M12 5v14"/></svg>',
    sweat:
      '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5"><path d="M12 3s5.5 6 5.5 10a5.5 5.5 0 0 1-11 0C6.5 9 12 3 12 3Z"/><path d="M9.5 14.5c.4 1.2 1.3 1.9 2.5 1.9"/></svg>',
    hair:
      '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5"><path d="M4 20c2-6 3-9 8-9s6 3 8 9"/><path d="M8 11c0-3 1.5-6 4-6s4 3 4 6"/></svg>',
    hairRemoval:
      '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5"><path d="M5 19c1.5-5 2.5-8 7-8s5.5 3 7 8"/><path d="M8 10c0-3 1.5-5.5 4-5.5s4 2.5 4 5.5"/><path d="m18 4 1.5-1.5M20 8h1.5"/></svg>',
    scalp:
      '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5"><path d="M12 3s5 5.5 5 9.5a5 5 0 0 1-10 0C7 8.5 12 3 12 3Z"/><path d="M9.5 13.5c.4 1 1.2 1.6 2.3 1.6"/></svg>',
    other:
      '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5"><circle cx="12" cy="12" r="8"/><path d="M9.5 9a2.5 2.5 0 1 1 4 2c-.9.6-1.5 1.2-1.5 2.3M12 17h.01"/></svg>',
  };

  const quizOptions = {
    face: [
      { value: "pigment", label: "Пигментация", icon: quizIcons.pigment },
      { value: "dull", label: "Тусклый цвет", icon: quizIcons.dull },
      { value: "wrinkles", label: "Морщины", icon: quizIcons.wrinkles },
      { value: "oval", label: "Овал и брыли", icon: quizIcons.oval },
      { value: "acne", label: "Акне и поры", icon: quizIcons.acne },
      { value: "vessels", label: "Сосуды", icon: quizIcons.vessels },
      { value: "dry", label: "Сухость", icon: quizIcons.dry },
      { value: "other", label: "Другое / не знаю", icon: quizIcons.other },
    ],
    body: [
      { value: "pigment", label: "Пигментация и сосуды", icon: quizIcons.pigment },
      { value: "acne", label: "Акне и загрязнения", icon: quizIcons.acne },
      { value: "density", label: "Плотность и текстура", icon: quizIcons.density },
      { value: "dry", label: "Сухость и шелушение", icon: quizIcons.dry },
      { value: "sweat", label: "Повышенная потливость", icon: quizIcons.sweat },
      { value: "hair-removal", label: "Нежелательные волосы", icon: quizIcons.hairRemoval },
      { value: "other", label: "Другое / не знаю", icon: quizIcons.other },
    ],
    hair: [
      { value: "loss", label: "Выпадение и поредение", icon: quizIcons.hair },
      { value: "scalp", label: "Жирность и шелушение", icon: quizIcons.scalp },
      { value: "unwanted", label: "Лишние волосы", icon: quizIcons.hairRemoval },
      { value: "other", label: "Другое / не знаю", icon: quizIcons.other },
    ],
  };

  const quizMeta = [
    ["Формат", "индивидуально"],
    ["Курс", "по показаниям"],
  ];

  const quizConsultation = {
    title: "Консультационный приём",
    tag: "Начнём с разговора",
    text: "Врач-косметолог оценит состояние кожи, обсудит задачи и предложит подходящий протокол — или честно скажет, если нужен другой специалист.",
    link: "services.html#consultation",
    service: "Консультационный приём врача-косметолога",
    meta: quizMeta,
  };

  const quizResults = {
    face: {
      pigment: {
        title: "BBL Hero — фотоомоложение",
        tag: "Пигмент и тон",
        text: "BBL Hero — широкополосный свет для работы с пигментацией и неровным тоном. Зону и параметры врач подбирает после осмотра кожи.",
        link: "bbl-hero.html",
        service: "BBL Hero",
        meta: quizMeta,
      },
      vessels: {
        title: "BBL Hero — фотоомоложение",
        tag: "Сосуды и покраснения",
        text: "BBL Hero — деликатная фототерапия для сосудистых изменений и покраснений. Показания и протокол врач обсуждает на консультации.",
        link: "bbl-hero.html",
        service: "BBL Hero",
        meta: quizMeta,
      },
      dull: {
        title: "Revixan Quatro + уход",
        tag: "Тон и свежесть",
        text: "Revixan Quatro — мягкая фототерапия для тусклого тона и восстановления кожи. При необходимости врач дополнит протокол уходом.",
        link: "revixan.html",
        service: "Revixan Quatro",
        meta: quizMeta,
      },
      acne: {
        title: "Revixan Quatro + уход",
        tag: "Акне и воспаления",
        text: "Revixan Quatro — фототерапия для воспалительных элементов и покраснений. При активном акне сначала важна тактика дерматолога: процедура не заменяет лечение.",
        link: "revixan.html",
        service: "Revixan Quatro",
        meta: quizMeta,
      },
      wrinkles: {
        title: "Sylfirm X — игольчатый RF",
        tag: "Плотность и морщины",
        text: "Sylfirm X — игольчатый RF для работы с плотностью кожи и мелкими морщинами. Зону и интенсивность врач подбирает после осмотра.",
        link: "sylfirm-x.html",
        service: "Sylfirm X",
        meta: quizMeta,
      },
      oval: {
        title: "Sylfirm X — игольчатый RF",
        tag: "Овал и плотность",
        text: "Sylfirm X — деликатная RF-методика для работы с плотностью кожи и овалом. План процедур врач составляет после осмотра.",
        link: "sylfirm-x.html",
        service: "Sylfirm X",
        meta: quizMeta,
      },
      dry: {
        title: "Биоревитализация",
        tag: "Увлажнение",
        text: "Биоревитализация — инъекционное увлажнение кожи. Препарат и схему врач подбирает после осмотра.",
        link: "injections.html#biorevitalization",
        service: "Биоревитализация",
        meta: quizMeta,
      },
      other: quizConsultation,
    },
    body: {
      pigment: {
        title: "BBL Hero — протоколы для тела",
        tag: "Пигмент и сосуды",
        text: "BBL Hero работает с пигментацией и сосудистыми изменениями. Для тела предусмотрены отдельные протоколы: декольте, спина, руки, живот и бёдра. Зону и параметры врач подбирает после осмотра.",
        link: "bbl-hero.html",
        service: "BBL Hero",
        meta: quizMeta,
      },
      acne: {
        title: "Дерматологическая чистка спины",
        tag: "Кожа спины",
        text: "Профессиональная дерматологическая чистка для кожи спины. При активном акне сначала нужна тактика дерматолога: процедура не заменяет лечение, а врач подскажет, когда она уместна.",
        link: "prices.html?search=Дерматологическая%20чистка%20спины",
        service: "Дерматологическая чистка спины",
        meta: quizMeta,
      },
      density: {
        title: "Sylfirm X — зоны тела",
        tag: "Плотность и текстура",
        text: "Sylfirm X — игольчатый RF для работы с плотностью и текстурой кожи. В прайсе клиники есть зоны тела: живот, декольте, кисти рук и шея. Конкретную зону и протокол врач определяет после осмотра.",
        link: "sylfirm-x.html",
        service: "Sylfirm X",
        meta: quizMeta,
      },
      dry: {
        title: "HydraTouch H2 — уход для тела",
        tag: "Увлажнение и очищение",
        text: "HydraTouch H2 — водородный гидропилинг и увлажняющий уход без инъекций. Для тела зону, набор этапов и интенсивность врач подбирает после осмотра кожи.",
        link: "hydratouch-h2.html",
        service: "HydraTouch H2",
        meta: quizMeta,
      },
      sweat: {
        title: "Ботулинотерапия — гипергидроз",
        tag: "Повышенная потливость",
        text: "В клинике применяется Диспорт при гипергидрозе. Дозировку и зону врач определяет после осмотра.",
        link: "injections.html#botox",
        service: "Ботулинотерапия",
        meta: quizMeta,
      },
      "hair-removal": {
        title: "BBL Hero — фотоэпиляция",
        tag: "Нежелательные волосы",
        text: "BBL Hero — фотоэпиляция волос на лице и теле. Число сеансов зависит от зоны и типа волоса; протокол врач подбирает после осмотра.",
        link: "bbl-hero.html",
        service: "BBL Hero",
        meta: quizMeta,
      },
      other: quizConsultation,
    },
    hair: {
      loss: {
        title: "Sylfirm X — кожа головы",
        tag: "Волосистая зона",
        text: "В прайсе клиники есть протокол Sylfirm X для волосистой зоны головы. Показания и ожидания врач обсуждает на консультации; при выраженном или резком выпадении важно исключить причины со стороны здоровья и при необходимости обратиться к профильному специалисту.",
        link: "sylfirm-x.html",
        service: "Sylfirm X",
        meta: quizMeta,
      },
      scalp: {
        title: "HydraTouch H2 — уход за кожей головы",
        tag: "Кожа головы",
        text: "HydraTouch H2 — водородный гидропилинг и увлажняющий уход; в протоколе предусмотрена работа с кожей головы. Зону и интенсивность врач определяет после осмотра.",
        link: "hydratouch-h2.html",
        service: "HydraTouch H2",
        meta: quizMeta,
      },
      unwanted: {
        title: "BBL Hero — фотоэпиляция",
        tag: "Лишние волосы",
        text: "BBL Hero — фотоэпиляция волос на лице и теле. Число сеансов зависит от зоны и типа волоса; протокол врач подбирает после осмотра.",
        link: "bbl-hero.html",
        service: "BBL Hero",
        meta: quizMeta,
      },
      other: quizConsultation,
    },
  };

  const showQuizStep = (index) => {
    quizSteps.forEach((s, i) => s.classList.toggle("is-active", i === index));
    quizDots.forEach((d, i) => {
      d.classList.toggle("is-done", i < index);
      d.classList.toggle("is-active", i === index);
    });
    quizIndex = index;
    if (quizCard) quizCard.scrollTop = 0;
  };

  const renderQuizConcernOptions = (zone) => {
    if (!quizConcernOptions) return;
    const options = quizOptions[zone] || quizOptions.face;
    quizConcernOptions.innerHTML = options
      .map(
        (option) => `
          <button class="quiz-option" type="button" data-value="${option.value}">
            ${option.icon}
            ${option.label}
          </button>
        `
      )
      .join("");
  };

  const resetQuiz = () => {
    quizState.zone = "";
    quizState.concern = "";
    quizState.age = "";
    renderQuizConcernOptions("face");
    $$(".quiz-option").forEach((o) => o.classList.remove("is-selected"));
    if (quizResult) quizResult.classList.remove("is-active");
    showQuizStep(0);
  };

  const quizRecommend = () => {
    const { zone, concern } = quizState;
    const byZone = quizResults[zone] || quizResults.face;
    const result = byZone[concern] || quizConsultation;

    const card = $(".quiz-result__card");
    if (card) {
      card.innerHTML = `
        <span class="tag tag--brown">${result.tag || "Ваш следующий шаг"}</span>
        <h3>${result.title}</h3>
        <p>${result.text}</p>
        <div class="quiz-result__meta">
          ${result.meta.map(([k, v]) => `<div><strong>${k}</strong>${v}</div>`).join("")}
        </div>
      `;
    }
    const actions = $(".quiz-result__actions");
    if (actions) {
      actions.innerHTML = `
        <a class="btn btn--sm" href="${result.link}">Подробнее <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6"><path d="M5 12h14M13 6l6 6-6 6"/></svg></a>
        <button class="btn btn--ghost btn--sm" type="button" data-open-booking data-service="${result.service}">Записаться</button>
      `;
      const bookBtn = $("[data-open-booking]", actions);
      if (bookBtn) {
        bookBtn.addEventListener("click", (e) => {
          e.preventDefault();
          closeModal(quizModal);
          if (bookingService) {
            const option = Array.from(bookingService.options).find((o) => o.value === result.service);
            bookingService.value = option ? result.service : "";
          }
          openModal(bookingModal);
        });
      }
    }
    if (quizResult) quizResult.classList.add("is-active");
    quizSteps.forEach((s) => s.classList.remove("is-active"));
    quizDots.forEach((d) => d.classList.remove("is-active"));
    if (quizCard) quizCard.scrollTop = 0;
  };

  $$("[data-open-quiz]").forEach((btn) => {
    btn.addEventListener("click", (e) => {
      e.preventDefault();
      if (!quizModal) return;
      resetQuiz();
      openModal(quizModal);
    });
  });

  const quizRoot = $(".quiz");
  if (quizRoot) {
    quizRoot.addEventListener("click", (e) => {
      const option = e.target.closest(".quiz-option");
      if (!option || !quizRoot.contains(option)) return;
      const step = option.closest(".quiz__step");
      if (!step) return;
      const key = step.dataset.key;
      const value = option.dataset.value;

      if (key === "zone") {
        quizState.zone = value;
        quizState.concern = "";
        quizState.age = "";
        renderQuizConcernOptions(value);
        if (quizSteps[1]) {
          $$(".quiz-option", quizSteps[1]).forEach((o) => o.classList.remove("is-selected"));
        }
        if (quizSteps[2]) {
          $$(".quiz-option", quizSteps[2]).forEach((o) => o.classList.remove("is-selected"));
        }
      } else {
        quizState[key] = value;
      }

      $$(".quiz-option", step).forEach((o) => o.classList.remove("is-selected"));
      option.classList.add("is-selected");
      setTimeout(() => {
        if (key === "zone") {
          if (quizIndex === 0) showQuizStep(1);
          return;
        }
        if (quizIndex < quizSteps.length - 1) showQuizStep(quizIndex + 1);
        else quizRecommend();
      }, 220);
    });
  }

  $$("[data-quiz-back]").forEach((btn) =>
    btn.addEventListener("click", () => {
      if (quizResult && quizResult.classList.contains("is-active")) {
        quizResult.classList.remove("is-active");
        showQuizStep(quizSteps.length - 1);
      } else if (quizIndex > 0) {
        showQuizStep(quizIndex - 1);
      }
    })
  );

  $$("[data-quiz-reset]").forEach((btn) =>
    btn.addEventListener("click", () => {
      resetQuiz();
    })
  );

  if (quizModal) {
    renderQuizConcernOptions("face");
  }

  /* ------------------------------------------------------------
     Forms
     ------------------------------------------------------------ */
  const phoneMask = (value) => {
    const digits = value.replace(/\D/g, "").replace(/^8/, "7").replace(/^([^7])/, "7$1");
    const d = digits.slice(0, 11);
    let out = "+7";
    if (d.length > 1) out += " (" + d.slice(1, 4);
    if (d.length >= 4) out += ") " + d.slice(4, 7);
    if (d.length >= 7) out += "-" + d.slice(7, 9);
    if (d.length >= 9) out += "-" + d.slice(9, 11);
    return out;
  };

  $$('input[type="tel"]').forEach((input) => {
    input.addEventListener("input", () => {
      input.value = phoneMask(input.value);
    });
  });

  const submitForm = (form) => {
    const success = $(".form-success", form.parentElement) || $(".form-success", form);
    const endpoint = window.IVLEVA_FORM_ENDPOINT;
    const data = Object.fromEntries(new FormData(form).entries());

    const showSuccess = () => {
      form.style.display = "none";
      if (success) success.classList.add("is-visible");
      form.reset();
    };

    // MAX клиники; номер для мессенджеров и MAX: +7 (962) 485-38-18
    const maxChatUrl = window.IVLEVA_MAX_CHAT_URL || "https://max.ru/id7453354561_biz";

    const showMaxHandoff = () => {
      const lines = ["Заявка с сайта клиники «Ивлева»"];
      if (data.name) lines.push(`Имя: ${data.name}`);
      if (data.phone) lines.push(`Телефон: ${data.phone}`);
      if (data.service) lines.push(`Услуга: ${data.service}`);
      if (data.comment) lines.push(`Комментарий: ${data.comment}`);
      if (data.marketing_consent) lines.push("Согласие на рекламные сообщения: да");
      const message = lines.join("\n");

      // Open MAX while still inside the user gesture; clipboard is best-effort.
      window.open(maxChatUrl, "_blank", "noopener");
      if (navigator.clipboard?.writeText) {
        navigator.clipboard.writeText(message).catch(() => {});
      }

      if (success) {
        const title = $("h3", success);
        const description = $("p", success);
        if (title) title.textContent = "Заявка подготовлена";
        if (description) {
          description.textContent =
            "Откройте чат MAX клиники, вставьте текст заявки и отправьте его администратору. Запись подтвердит администратор после получения заявки. Если текст не скопировался, используйте поле ниже.";
        }

        success.querySelector(".form-success__max")?.remove();
        const handoff = document.createElement("div");
        handoff.className = "form-success__max";

        const link = document.createElement("a");
        link.className = "btn btn--wide";
        link.href = maxChatUrl;
        link.target = "_blank";
        link.rel = "noopener";
        link.textContent = "Открыть чат MAX";

        const textarea = document.createElement("textarea");
        textarea.readOnly = true;
        textarea.value = message;
        textarea.setAttribute("aria-label", "Текст заявки для отправки в MAX");

        const copy = document.createElement("button");
        copy.type = "button";
        copy.className = "btn btn--ghost btn--wide";
        copy.textContent = "Скопировать текст";
        copy.addEventListener("click", () => {
          textarea.select();
          if (navigator.clipboard?.writeText) {
            navigator.clipboard.writeText(message).catch(() => {});
          } else {
            document.execCommand("copy");
          }
          copy.textContent = "Скопировано";
          setTimeout(() => (copy.textContent = "Скопировать текст"), 1800);
        });

        handoff.append(link, textarea, copy);
        success.appendChild(handoff);
      }

      form.style.display = "none";
      if (success) success.classList.add("is-visible");
      form.reset();
    };

    if (endpoint) {
      fetch(endpoint, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(data),
      })
        .then((r) => {
          if (!r.ok) throw new Error("Request failed");
          showSuccess();
        })
        .catch(() => {
          alert("Не удалось отправить заявку. Пожалуйста, позвоните нам: +7 (351) 216-35-15 или +7 (962) 485-35-15");
        });
    } else {
      showMaxHandoff();
    }
  };

  $$("form[data-form]").forEach((form) => {
    form.addEventListener("submit", (e) => {
      e.preventDefault();
      const phone = $('input[type="tel"]', form);
      const name = $('input[name="name"]', form);
      if (name && !name.value.trim()) {
        name.focus();
        return;
      }
      if (phone && phone.value.replace(/\D/g, "").length < 11) {
        phone.focus();
        phone.style.borderColor = "#b44";
        setTimeout(() => (phone.style.borderColor = ""), 1800);
        return;
      }
      const requiredConsents = $$('input[name="policy_ack"], input[name="consent"]', form);
      const missingConsent = requiredConsents.find((input) => !input.checked);
      if (missingConsent) {
        missingConsent.focus();
        return;
      }
      submitForm(form);
    });
  });

  /* ------------------------------------------------------------
     Catalog filters
     ------------------------------------------------------------ */
  const catalogGrid = $(".catalog__grid");
  if (catalogGrid) {
    const chips = $$(".catalog__toolbar .chip");
    const cards = $$(".service-card", catalogGrid);
    const count = $(".catalog__count");
    const empty = $(".catalog__empty");

    const filter = (value) => {
      let visible = 0;
      cards.forEach((card) => {
        const show = value === "all" || card.dataset.category === value;
        card.style.display = show ? "" : "none";
        if (show) visible++;
      });
      if (count) count.textContent = `Показано ${visible} из ${cards.length}`;
      if (empty) empty.classList.toggle("is-visible", visible === 0);
    };

    chips.forEach((chip) => {
      chip.addEventListener("click", () => {
        chips.forEach((c) => c.classList.remove("is-active"));
        chip.classList.add("is-active");
        filter(chip.dataset.filter);
      });
    });
    filter("all");
  }

  /* ------------------------------------------------------------
     Price search
     ------------------------------------------------------------ */
  const priceSearch = $("#price-search");
  if (priceSearch) {
    const groups = $$(".price-group");
    const sections = $$("[data-price-section]");
    const empty = $(".prices__empty");
    const counter = $("[data-price-count]");
    const initialCount = counter ? counter.textContent.trim() : "";
    priceSearch.addEventListener("input", () => {
      const q = priceSearch.value.trim().toLowerCase();
      let any = false;
      let total = 0;
      groups.forEach((group) => {
        const groupName = [
          $(".price-group__head h3", group)?.textContent || "",
          $(".price-group__note", group)?.textContent || "",
        ].join(" ").toLowerCase();
        const groupMatch = !!q && groupName.includes(q);
        let visible = 0;
        $$(".price-table__row", group).forEach((row) => {
          const show = !q || groupMatch || row.textContent.toLowerCase().includes(q);
          row.classList.toggle("is-hidden", !show);
          if (show) visible++;
        });
        group.style.display = visible ? "" : "none";
        if (visible) {
          any = true;
          total += visible;
        }
      });
      sections.forEach((section) => {
        const hasVisible = $$(".price-group", section).some((group) => group.style.display !== "none");
        section.style.display = hasVisible ? "" : "none";
      });
      if (empty) empty.classList.toggle("is-visible", !any);
      if (counter) counter.textContent = q ? `Найдено: ${total}` : initialCount;
    });

    const initialPriceQuery = new URLSearchParams(window.location.search).get("search");
    if (initialPriceQuery) {
      priceSearch.value = initialPriceQuery;
      priceSearch.dispatchEvent(new Event("input", { bubbles: true }));
    }
  }

  /* ------------------------------------------------------------
     Cookie banner
     ------------------------------------------------------------ */
  const cookie = $("#cookie");
  if (cookie) {
    const key = "ivleva_cookie_ok_v2";
    let cookieAccepted = false;
    try {
      cookieAccepted = localStorage.getItem(key) === "1";
    } catch (error) {
      cookieAccepted = false;
    }
    if (!cookieAccepted) {
      cookie.classList.add("is-visible");
    }
    $$("[data-cookie-accept]", cookie).forEach((btn) =>
      btn.addEventListener("click", () => {
        try {
          localStorage.setItem(key, "1");
        } catch (error) {
          /* storage может быть недоступен в приватном режиме */
        }
        cookie.classList.remove("is-visible");
      })
    );
    $$("[data-cookie-close]", cookie).forEach((btn) =>
      btn.addEventListener("click", () => cookie.classList.remove("is-visible"))
    );
  }

  /* ------------------------------------------------------------
     Video: play only when visible
     ------------------------------------------------------------ */
  const videos = $$("video[data-autoplay]");
  if (videos.length && "IntersectionObserver" in window) {
    const vio = new IntersectionObserver(
      (entries) => {
        entries.forEach((entry) => {
          const video = entry.target;
          if (entry.isIntersecting) {
            const p = video.play();
            if (p && p.catch) p.catch(() => {});
          } else {
            video.pause();
          }
        });
      },
      { threshold: 0.2 }
    );
    videos.forEach((v) => vio.observe(v));
  }

  /* ------------------------------------------------------------
     Атлас процедур: подсветка зон по аппарату
     ------------------------------------------------------------ */
  const atlasBoard = $("[data-atlas-board]");
  if (atlasBoard) {
    const atlasButtons = $$("[data-atlas-legend] [data-apparatus]");
    const atlasHint = $("[data-atlas-hint]");
    const atlasDefaultHint = atlasHint ? atlasHint.textContent.trim() : "";
    const atlasNames = {
      bbl: "BBL Hero",
      sylfirm: "Sylfirm X",
      hydratouch: "HydraTouch H2",
      revixan: "Revixan Quatro",
    };
    atlasButtons.forEach((btn) => {
      btn.addEventListener("click", () => {
        const key = btn.getAttribute("data-apparatus");
        const isActive = atlasBoard.getAttribute("data-active") === key;
        if (isActive) {
          atlasBoard.removeAttribute("data-active");
        } else {
          atlasBoard.setAttribute("data-active", key);
        }
        atlasButtons.forEach((other) => {
          const active = !isActive && other === btn;
          other.setAttribute("aria-pressed", active ? "true" : "false");
        });
        if (atlasHint) {
          atlasHint.textContent = isActive
            ? atlasDefaultHint
            : "На рисунках подсвечены зоны аппарата " + (atlasNames[key] || btn.textContent.trim()) + ".";
        }
      });
    });
  }

  /* ------------------------------------------------------------
     Current year
     ------------------------------------------------------------ */
  $$("[data-year]").forEach((el) => (el.textContent = new Date().getFullYear()));
})();
