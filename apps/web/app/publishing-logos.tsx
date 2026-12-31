const platforms = [
  {
    name: "Amazon Kindle",
    logo: (
      <img
        src="/publishing/kindle.svg"
        width={148}
        height={33}
        alt=""
        className="dark:invert mt-1 h-auto w-[min(80%,148px)]"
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
          className="dark:invert -mt-1 h-auto w-[0.85em]"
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
        className="dark:invert mt-1 h-auto w-[min(76%,144px)]"
      />
    ),
  },
  {
    name: "Barnes & Noble",
    logo: (
      <img
        src="/publishing/barnes-noble.svg"
        width={200}
        height={17}
        alt=""
        className="dark:invert h-auto w-[min(90%,200px)]"
      />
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
