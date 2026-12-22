// Kept for pages saved before the December 2026 redesign. Loads the current page.
if(!sessionStorage.getItem("fresh")){sessionStorage.setItem("fresh","1");location.replace(location.pathname+"?fresh="+Date.now()+location.hash);}
