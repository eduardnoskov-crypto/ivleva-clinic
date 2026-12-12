(() => {
  const feed = document.querySelector("[data-vk-feed]");
  if (!feed) return;

  const source = "https://vk.ru/id463800093";
  const updated = document.querySelector("[data-vk-updated]");
  const modal = document.querySelector("#vk-post-modal");
  const modalDate = modal?.querySelector("[data-vk-post-date]");
  const modalText = modal?.querySelector("[data-vk-post-text]");
  const modalGallery = modal?.querySelector("[data-vk-post-gallery]");

  const setStatus = (text, withLink = false) => {
    feed.innerHTML = "";
    const box = document.createElement("div");
    box.className = "vk-feed__status";
    box.append(document.createTextNode(text));
    if (withLink) {
      const link = document.createElement("a");
      link.href = source;
      link.target = "_blank";
      link.rel = "noopener";
      link.textContent = " Открыть профиль во ВКонтакте →";
      box.appendChild(link);
    }
    feed.appendChild(box);
  };

  const openPost = (post) => {
    if (!modal) return;
    if (modalDate) {
      modalDate.textContent = post.date_label
        ? `ВКонтакте · ${post.date_label}`
        : "ВКонтакте";
    }
    if (modalText) modalText.textContent = post.text || "";
    if (modalGallery) {
      modalGallery.replaceChildren();
      const images = Array.isArray(post.images) ? post.images : [];
      images.forEach((src) => {
        const img = document.createElement("img");
        img.src = src;
        img.alt = "Фотография из публикации клиники Ивлева";
        img.loading = "lazy";
        img.decoding = "async";
        modalGallery.appendChild(img);
      });
    }
    modal.classList.add("is-open");
    modal.setAttribute("aria-hidden", "false");
    document.body.classList.add("is-locked");
    modal.querySelector(".modal__close")?.focus();
  };

  const mediaFor = (post) => {
    const media = document.createElement("button");
    media.type = "button";
    media.className = "journal-card__media vk-post__media";
    media.setAttribute("aria-label", "Открыть публикацию");

    const image = Array.isArray(post.images) ? post.images[0] : "";
    if (image) {
      const img = document.createElement("img");
      img.src = image;
      img.alt = "Публикация клиники Ивлева во ВКонтакте";
      img.loading = "lazy";
      img.decoding = "async";
      media.appendChild(img);
    } else {
      media.classList.add("vk-post__media--empty");
      const mark = document.createElement("span");
      mark.textContent = "ВКонтакте";
      media.appendChild(mark);
    }

    const tag = document.createElement("span");
    tag.className = "journal-card__cat";
    tag.textContent = "ВКонтакте";
    media.appendChild(tag);

    if (Array.isArray(post.images) && post.images.length > 1) {
      const count = document.createElement("span");
      count.className = "vk-post__count";
      count.textContent = `+${post.images.length - 1} фото`;
      media.appendChild(count);
    }

    media.addEventListener("click", () => openPost(post));
    return media;
  };

  const renderPost = (post) => {
    const card = document.createElement("article");
    card.className = "journal-card vk-post";
    card.appendChild(mediaFor(post));

    const body = document.createElement("div");
    body.className = "journal-card__body";

    const meta = document.createElement("div");
    meta.className = "journal-card__meta";
    const date = document.createElement("span");
    date.textContent = post.date_label || "ВКонтакте";
    const label = document.createElement("span");
    label.textContent = "пост";
    meta.append(date, label);

    const text = document.createElement("p");
    text.className = "vk-post__text";
    text.textContent = post.text || "";

    const footer = document.createElement("div");
    footer.className = "vk-post__footer";
    const open = document.createElement("button");
    open.type = "button";
    open.className = "link-arrow vk-post__open";
    open.textContent = "Читать пост ";
    const arrow = document.createElement("span");
    arrow.setAttribute("aria-hidden", "true");
    arrow.textContent = "→";
    open.appendChild(arrow);
    open.addEventListener("click", () => openPost(post));
    footer.appendChild(open);

    body.append(meta, text, footer);
    card.appendChild(body);
    return card;
  };

  fetch("assets/data/vk-posts.json", { cache: "no-cache" })
    .then((response) => {
      if (!response.ok) throw new Error("VK feed is unavailable");
      return response.json();
    })
    .then((data) => {
      const posts = Array.isArray(data.posts) ? data.posts.slice(0, 9) : [];
      if (!posts.length) {
        setStatus("Пока нет публикаций для показа.", true);
        return;
      }
      feed.innerHTML = "";
      posts.forEach((post) => feed.appendChild(renderPost(post)));
      if (updated) {
        updated.textContent = data.updated_label
          ? `Обновлено ${data.updated_label}`
          : "Обновляется из ВКонтакте";
      }
    })
    .catch(() => {
      setStatus("Не удалось загрузить публикации из ВКонтакте.", true);
    });
})();
