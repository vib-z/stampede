'use strict';

function timestamp(ms) {
  const two = n => String(n).padStart(2, '0');
  return two(Math.floor(ms / 60000)) + ':' + two(Math.floor(ms / 1000) % 60)
    + '.' + String(ms % 1000).padStart(3, '0');
}

function dimensions(w, h, limit) {
  const scale = Math.min(1, limit / Math.max(w, h));
  return [w, h].map(value => Math.max(1, Math.round(value * scale)));
}

function encodeRGB(canvas) {
  const {width, height} = canvas;
  const pixels = canvas.getContext('2d').getImageData(0, 0, width, height).data;
  const bytes = new Uint8Array(width * height * 3);
  for (let i = 0, j = 0; i < pixels.length; i += 4) {
    bytes[j++] = pixels[i];
    bytes[j++] = pixels[i + 1];
    bytes[j++] = pixels[i + 2];
  }
  const chunks = [];
  for (let i = 0; i < bytes.length; i += 16384) {
    chunks.push(String.fromCharCode(...bytes.subarray(i, i + 16384)));
  }
  return btoa(chunks.join(''));
}

function valid(text) {
  return text.trim() && Array.from(text).length <= 500 &&
    !/[\p{Cc}\p{Cs}\p{Zl}\p{Zp}\u061c\u200e\u200f\u202a-\u202e\u2066-\u2069]/u.test(text);
}

function brief(expected, pins) {
  if (!valid(expected) || !pins.length || pins.length > 4) throw Error('Check the text and pins.');
  const frames = pins.map(({ms, canvas}, i) => {
    const {width, height} = canvas;
    if (!Number.isInteger(ms) || ms < 0 || ms > 120000 || (i && ms <= pins[i - 1].ms)
        || width < 1 || height < 1 || Math.max(width, height) > 1024) {
      throw Error('Check the pinned moments.');
    }
    return {ms, width, height, rgb: encodeRGB(canvas)};
  });
  const file = new Blob(['stampede screen brief v1\n', JSON.stringify({expected, frames})],
    {type: 'application/octet-stream'});
  if (file.size > 17 * 1024 * 1024) throw Error('Remove a pin to reduce the file size.');
  return file;
}

const $ = id => document.getElementById(id);
const expected = $('expected');
const privacy = $('privacy');
let video, url, scan, timer;
let pins = [];
let ready = false;

function message(text) {
  $('message').textContent = text;
}

function update() {
  $('length').textContent = Array.from(expected.value).length + ' / 500';
  const reason = !pins.length ? 'Pin at least one moment.'
    : !expected.value.trim() ? 'Describe the expected behaviour.'
    : !valid(expected.value) ? 'Use one line of up to 500 characters without control characters.'
    : '';
  privacy.disabled = Boolean(reason);
  $('save').disabled = Boolean(reason) || !privacy.checked || Boolean(scan);
  $('reason').textContent = reason || (scan ? 'Wait for suggestions or cancel.' :
    !privacy.checked ? 'Complete the privacy check.' : '');
  $('suggest').disabled = !ready || pins.length >= 4;
  $('suggest').textContent = scan ? 'Cancel' : 'Suggest moments';
  $('pin').disabled = !ready || Boolean(scan) || pins.length >= 4 || video.seeking || video.readyState < 2;
}

function changed() {
  privacy.checked = false;
  update();
}

function render() {
  $('pins').replaceChildren();
  $('count').textContent = pins.length + ' / 4';
  $('hint').textContent = pins.length ? 'Select an image to inspect it at full size. Remove a pin to change it.'
    : 'Pause or seek, then pin up to four moments.';
  for (const pin of pins) {
    const item = document.createElement('li');
    const inspect = document.createElement('button');
    const remove = document.createElement('button');
    const time = timestamp(pin.ms);
    inspect.className = 'mono';
    inspect.setAttribute('aria-label', 'Inspect ' + time);
    inspect.append(pin.canvas, time);
    inspect.onclick = () => {
      $('stamp').textContent = time;
      const copy = pin.canvas.cloneNode();
      copy.getContext('2d').drawImage(pin.canvas, 0, 0);
      $('preview').replaceChildren(copy);
      $('preview').scrollTo(0, 0);
      $('review').showModal();
    };
    remove.textContent = 'Remove';
    remove.setAttribute('aria-label', 'Remove ' + time);
    remove.onclick = () => {
      cancelScan();
      pins.splice(pins.indexOf(pin), 1);
      render();
      message('Removed ' + time + '.');
      $('pin').focus();
    };
    item.append(inspect, remove);
    $('pins').append(item);
  }
  changed();
}

function dispose(media) {
  media.pause();
  media.removeAttribute('src');
  media.load();
}

function cancelScan() {
  scan?.abort();
  scan = null;
}

function reset() {
  cancelScan();
  clearTimeout(timer);
  ready = false;
  if (video) {
    const old = video;
    video = null;
    dispose(old);
    old.remove();
    URL.revokeObjectURL(url);
  }
  $('review').close();
  $('preview').replaceChildren();
  $('name').textContent = '';
  $('time').textContent = '';
  $('empty').hidden = false;
  $('editor').hidden = $('selection').hidden = true;
  $('example').hidden = false;
  pins = [];
  render();
  message('');
}

function openClip(file) {
  if (!file || !/\.(mp4|webm)$/i.test(file.name) || !file.size) {
    message('Choose one non-empty MP4 or WebM recording.');
    return;
  }
  reset();
  $('example').hidden = $('empty').hidden = true;
  $('editor').hidden = $('selection').hidden = false;
  $('name').textContent = file.name;
  message('Opening recording…');
  const clip = video = document.createElement('video');
  clip.controls = clip.playsInline = true;
  clip.setAttribute('aria-label', 'Screen recording');
  $('player').append(clip);
  const fail = text => {
    if (clip !== video) return;
    reset();
    message(text);
    $('choose').focus();
  };
  const durationOK = () => {
    if (video !== clip) return false;
    if (!clip.videoWidth || !clip.videoHeight || !Number.isFinite(clip.duration) || clip.duration <= 0) {
      fail('Cannot read a video with a known length. Export the recording again as MP4 or WebM.');
      return false;
    }
    if (clip.duration > 120) {
      fail('This recording is longer than two minutes. Trim it and try again.');
      return false;
    }
    return true;
  };
  clip.onerror = () => fail('This browser cannot play the recording. Try another MP4 or WebM encoding.');
  // Some MediaRecorder WebMs only expose their length after seeking past the end.
  let probing = false;
  clip.onloadedmetadata = () => {
    if (video !== clip) return;
    if (clip.duration !== Infinity) return durationOK();
    probing = true;
    message('Checking recording length…');
    try { clip.currentTime = 121; } catch { durationOK(); }
  };
  clip.ondurationchange = () => { if (ready) durationOK(); };
  clip.ontimeupdate = () => {
    if (clip === video) $('time').textContent = timestamp(Math.round(clip.currentTime * 1000));
  };
  clip.onloadeddata = () => {
    if (probing || !durationOK()) return;
    clearTimeout(timer);
    ready = true;
    clip.ontimeupdate();
    message('');
    update();
  };
  clip.onseeking = () => {
    if (clip !== video || !ready) return;
    clearTimeout(timer);
    timer = setTimeout(() => {
      if (clip === video && clip.seeking) message('Seek stalled. Try another time or replace the recording.');
    }, 7000);
    update();
  };
  clip.oncanplay = () => {
    if (clip === video && ready) {
      if ($('message').textContent.startsWith('Seek stalled')) message('');
      update();
    }
  };
  clip.onseeked = () => {
    if (clip !== video) return;
    if (probing) {
      if (!durationOK()) return;
      probing = false;
      clip.currentTime = 0;
    } else if (!ready && clip.readyState >= 2) {
      clip.onloadeddata();
    } else {
      clip.oncanplay();
    }
  };
  timer = setTimeout(() => fail('Timed out reading the recording. Try another file.'), 15000);
  clip.src = url = URL.createObjectURL(file);
  clip.preload = 'auto';
  update();
  clip.focus();
}

function capture(media, limit = 1024) {
  if (media.seeking || media.readyState < 2 || !media.videoWidth) throw Error('Frame unavailable');
  const canvas = document.createElement('canvas');
  [canvas.width, canvas.height] = dimensions(media.videoWidth, media.videoHeight, limit);
  canvas.getContext('2d', {alpha:false}).drawImage(media, 0, 0, canvas.width, canvas.height);
  return {ms: Math.round(media.currentTime * 1000), canvas};
}

function add(items) {
  for (const item of items) {
    if (pins.length < 4 && !pins.some(p => p.ms === item.ms)) pins.push(item);
  }
  pins.sort((a, b) => a.ms - b.ms);
  render();
}

$('pin').onclick = () => {
  video.pause();
  try {
    const pin = capture(video);
    if (pins.some(p => p.ms === pin.ms)) return message('Already pinned. Seek to a different time.');
    add([pin]);
    message('Pinned ' + timestamp(pin.ms) + '.');
  } catch {
    message('Cannot read this frame. Seek to another moment and try again.');
  }
};

// One pending wait per detached reader. Abort also releases a stalled seek.
function wait(media, event, signal, start) {
  return new Promise((resolve, reject) => {
    const done = e => {
      clearTimeout(timeout);
      media.removeEventListener(event, done);
      media.removeEventListener('error', done);
      signal.removeEventListener('abort', done);
      if (e?.type === event) resolve();
      else reject(Error('Cannot read sample'));
    };
    const timeout = setTimeout(done, 5000);
    media.addEventListener(event, done);
    media.addEventListener('error', done);
    signal.addEventListener('abort', done);
    try { start(); } catch { done(); }
  });
}

function difference(a, b) {
  if (a.length !== b.length) return Infinity;
  let sum = 0;
  for (let i = 0; i < a.length; i++) sum += Math.abs(a[i] - b[i]);
  return sum / a.length;
}

function moments(samples, peak) {
  const selected = [peak, peak - 1];
  while (selected.length < 4) {
    let next = -1, distance = 0.35;
    for (let i = 0; i < samples.length; i++) {
      const nearest = Math.min(...selected.map(j => difference(samples[i], samples[j])));
      if (nearest > distance) {
        distance = nearest;
        next = i;
      }
    }
    if (next < 0) break;
    selected.push(next);
  }
  return selected;
}

async function suggest() {
  if (scan) {
    cancelScan();
    update();
    message('Suggestions cancelled.');
    return;
  }
  const task = scan = new AbortController();
  const reader = document.createElement('video');
  reader.muted = reader.playsInline = true;
  reader.preload = 'auto';
  update();
  message('Comparing frames…');
  const seek = async ms => {
    if (Math.round(reader.currentTime * 1000) !== ms) {
      await wait(reader, 'seeked', task.signal, () => { reader.currentTime = ms / 1000; });
    }
    if (task.signal.aborted || Math.abs(reader.currentTime * 1000 - ms) > 50) throw Error('Seek failed');
  };
  try {
    await wait(reader, 'loadeddata', task.signal, () => { reader.src = url; });
    const end = Math.max(0, Math.floor(video.duration * 1000) - 1);
    const steps = Math.min(24, Math.max(2, Math.ceil(video.duration * 2)));
    let prior, best = 0, peak = 0;
    const times = [], samples = [];
    for (let i = 0; i <= steps; i++) {
      const ms = Math.round(end * i / steps);
      times.push(ms);
      await seek(ms);
      const {canvas} = capture(reader, 96);
      const data = canvas.getContext('2d').getImageData(0, 0, canvas.width, canvas.height).data;
      samples.push(data);
      const score = prior ? difference(data, prior) : 0;
      if (score > best) { best = score; peak = i; }
      prior = data;
    }
    if (!best) return message('No visible change in the samples. Pin moments manually.');
    const candidates = [];
    for (const i of moments(samples, peak)) {
      if (times[i] === undefined || pins.some(p => p.ms === times[i])) continue;
      await seek(times[i]);
      candidates.push(capture(reader));
      if (pins.length + candidates.length === 4) break;
    }
    if (!candidates.length) return message('These moments are already pinned.');
    add(candidates);
    message('Added suggestions around ' + timestamp(times[peak]) + '. Remove any you don’t need.');
  } catch {
    if (task === scan) message('Could not sample this recording. Pause and pin moments manually.');
  } finally {
    dispose(reader);
    if (task === scan) {
      scan = null;
      update();
    }
  }
}

$('suggest').onclick = suggest;
$('close').onclick = () => $('review').close();
$('choose').onclick = $('replace').onclick = () => $('file').click();
$('file').onchange = event => {
  const file = event.target.files[0];
  event.target.value = '';
  if (file) openClip(file);
};
$('clear').onclick = () => {
  expected.value = '';
  reset();
  $('choose').focus();
};
document.ondragover = event => {
  event.preventDefault();
  document.body.classList.add('drag');
};
document.ondragleave = event => {
  if (!event.relatedTarget) document.body.classList.remove('drag');
};
document.ondrop = event => {
  event.preventDefault();
  document.body.classList.remove('drag');
  const files = event.dataTransfer.files;
  if (files.length === 1) openClip(files[0]);
  else message('Drop one recording at a time.');
};
expected.oninput = changed;
privacy.onchange = update;
$('save').onclick = () => {
  update();
  if ($('save').disabled) return;
  try {
    const link = document.createElement('a');
    link.href = URL.createObjectURL(brief(expected.value.trim(), pins));
    link.download = 'screen.stampede';
    document.body.append(link);
    setTimeout(() => URL.revokeObjectURL(link.href), 30000);
    link.click();
    link.remove();
    $('reason').textContent = 'Download requested. Check your downloads before starting a job.';
  } catch {
    $('reason').textContent = 'Could not save the brief. Check the text and try fewer pins.';
  }
};
reset();
