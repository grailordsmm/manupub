const platforms = [
  {
    name: "Amazon Kindle",
    logo: (
      <img
        src="/publishing/kindle.svg"
        width={148}
        height={33}
        alt=""
        className="mt-1 h-auto w-[min(80%,148px)]"
      />
    ),
  },
  {
    name: "Apple Books",
    logo: (
      <span className="flex items-center gap-1 text-[22px] font-semibold tracking-[-0.045em] sm:text-[26px]">
        <img
          src="/publishing/apple.svg"
          width={22}
          height={27}
          alt=""
          className="-mt-1 h-auto w-[0.85em]"
        />
        Books
      </span>
    ),
  },
  {
    name: "Rakuten Kobo",
    logo: (
      <img
        src="/publishing/kobo.svg"
        width={144}
        height={28}
        alt=""
        className="mt-1 h-auto w-[min(76%,144px)]"
      />
    ),
  },
  {
    name: "Google Play Books",
    logo: (
      <span className="flex items-center gap-[0.35em] text-[clamp(12px,3.6vw,18px)] font-medium tracking-[-0.04em] md:text-base lg:text-lg">
        <img
          src="/publishing/play-books.svg"
          width={22}
          height={25}
          alt=""
          className="h-auto w-[1.2em]"
        />
        Google Play Books
      </span>
    ),
  },
];

export function PublishingLogos() {
  return (
    <ul
      aria-label="EPUB publishing platforms"
      className="grid grid-cols-2 px-2 py-5 sm:px-8 sm:py-7 md:grid-cols-4"
      translate="no"
    >
      {platforms.map(({ name, logo }) => (
        <li key={name} className="flex min-h-16 items-center justify-center">
          <span
            role="img"
            aria-label={name}
            className="flex w-full justify-center"
          >
            {logo}
          </span>
        </li>
      ))}
    </ul>
  );
}
