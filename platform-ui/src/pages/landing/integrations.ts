import { el } from "../../ui/helpers";

const CHANNELS = [
  {
    id: "instagram",
    title: "Instagram DMs",
    desc: "Auto-reply to DMs, story replies, and mentions with your knowledge base.",
    logo: "/assets/logos/instagram.svg",
  },
  {
    id: "messenger",
    title: "Facebook Messenger",
    desc: "Answer Page messages 24/7 with the same RAG-powered bot.",
    logo: "/assets/logos/facebook.svg",
  },
  {
    id: "whatsapp",
    title: "WhatsApp",
    desc: "Connect via Embedded Signup and reply within the customer service window.",
    logo: "/assets/logos/whatsapp.svg",
  },
];

export function buildMetaChannelsSection(): HTMLElement {
  const section = el("section", "landing-section landing-section-gray landing-meta-hub landing-reveal");
  section.id = "channels";
  section.append(
    el("p", "landing-section-label", "Channels"),
    el("h2", "", "One AI assistant on Instagram, Facebook, and WhatsApp"),
    el("p", "landing-section-sub", "Connect your Meta accounts once. Every message routes through the same RAG4All brain."),
  );

  const split = el("div", "landing-meta-split");
  const hub = el("div", "landing-meta-hub-visual");
  const img = el("img", "landing-meta-hub-img") as HTMLImageElement;
  img.src = "/assets/illustrations/meta-channels.svg";
  img.alt = "Instagram, Messenger, and WhatsApp connected to one AI assistant";
  hub.appendChild(img);
  split.appendChild(hub);

  const grid = el("div", "landing-bento-2 landing-meta-cards");
  CHANNELS.forEach((c) => {
    const card = el("div", "landing-bento-card");
    const iconWrap = el("div", "landing-bento-icon");
    const logo = el("img") as HTMLImageElement;
    logo.src = c.logo;
    logo.alt = "";
    iconWrap.appendChild(logo);
    card.append(iconWrap, el("h3", "", c.title), el("p", "", c.desc));
    grid.appendChild(card);
  });
  split.appendChild(grid);
  section.appendChild(split);
  return section;
}
