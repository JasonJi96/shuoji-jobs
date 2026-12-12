async function pageFunction(context) {
  const { page, request } = context;
  const url = request.url.split("#")[0];
  let path = "";
  try {
    path = new URL(url).pathname.replace(/\/$/, "");
  } catch (error) {
    return { kind: "board", url };
  }
  const jobMatch = path.match(/\/graduate-employers\/([^/]+)\/jobs-internships\/([^/]+)$/);
  if (!jobMatch) {
    return { kind: "board", url };
  }
  const data = await page.evaluate(() => {
    const heading = document.querySelector("h1");
    const body = document.body ? document.body.innerText : "";
    return {
      title: heading ? heading.innerText.trim() : document.title,
      text: (body || "").slice(0, 12000),
    };
  });
  if (/opportunity expired/i.test(data.text || "")) {
    return { kind: "expired", url };
  }
  let location = "";
  const located = (data.text || "").match(/Location\s*\n+\s*([^\n]+)/i);
  if (located) {
    location = located[1].trim();
  }
  return {
    kind: "job",
    url,
    employerSlug: jobMatch[1],
    title: data.title,
    location,
    text: data.text,
  };
}
