export default {
  async fetch(request) {
    const url = new URL(request.url);
    const data = url.searchParams.get('d');
    if (!data) return new Response("No data", { status: 400 });

    const html = atob(data);
    return new Response(html, {
      headers: { 'content-type': 'text/html;charset=UTF-8' }
    });
  }
};