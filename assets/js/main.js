/*
	Site script. Based on the Miniport template by HTML5 UP (html5up.net | @ajlkn),
	free for personal and commercial use under the CCA 3.0 license (html5up.net/license).
	jQuery is no longer needed: the page only has to switch its animations on once it has loaded.
*/
window.addEventListener('load', function () {
	window.setTimeout(function () {
		document.body.classList.remove('is-preload');
	}, 100);
});
