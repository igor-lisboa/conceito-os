/* Birthday celebration (AUTH-043). Fireworks for about 2.5 seconds, never blocking clicks.
   "Stop for today" is remembered per day in this browser. With reduced motion, only the banner shows. */
(function () {
  var root = document.querySelector('.birthday-celebration');
  if (!root) return;
  var key = 'birthday-stop:' + root.getAttribute('data-birthday-key');
  var banner = root.querySelector('.birthday-banner');
  var canvas = root.querySelector('.birthday-fireworks');
  var stop = root.querySelector('[data-birthday-stop]');
  try {
    if (window.localStorage.getItem(key)) { root.remove(); return; }
  } catch (e) { /* storage blocked: the celebration simply shows again */ }

  banner.hidden = false;
  stop.addEventListener('click', function () {
    try { window.localStorage.setItem(key, '1'); } catch (e) { /* ignore */ }
    root.remove();
  });

  var reduceMotion = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  if (reduceMotion || !canvas.getContext) { canvas.remove(); return; }

  var ctx = canvas.getContext('2d');
  var colours = ['#ff91b5', '#dce9e9', '#1f5f6c', '#103f49', '#ffd27a', '#b9a8f0'];
  var particles = [];
  var started = Date.now();
  var lastBurst = 0;

  function resize() {
    canvas.width = window.innerWidth;
    canvas.height = window.innerHeight;
  }
  function burst() {
    var x = Math.random() * canvas.width;
    var y = Math.random() * canvas.height * 0.6;
    var colour = colours[Math.floor(Math.random() * colours.length)];
    for (var i = 0; i < 36; i++) {
      var angle = (Math.PI * 2 * i) / 36;
      var speed = 2 + Math.random() * 3;
      particles.push({ x: x, y: y, vx: Math.cos(angle) * speed, vy: Math.sin(angle) * speed, life: 1, colour: colour });
    }
  }
  function frame(now) {
    var running = Date.now() - started < 2500;
    if (running && now - lastBurst > 500) { burst(); lastBurst = now; }
    ctx.clearRect(0, 0, canvas.width, canvas.height);
    particles = particles.filter(function (p) { return p.life > 0; });
    particles.forEach(function (p) {
      p.x += p.vx; p.y += p.vy; p.vy += 0.05; p.life -= 0.015;
      ctx.globalAlpha = Math.max(p.life, 0);
      ctx.fillStyle = p.colour;
      ctx.fillRect(p.x, p.y, 3, 3);
    });
    ctx.globalAlpha = 1;
    if (running || particles.length) {
      window.requestAnimationFrame(frame);
    } else {
      canvas.remove();
    }
  }
  resize();
  window.addEventListener('resize', resize);
  window.requestAnimationFrame(frame);
})();
