const adminActions = new Map();
function registerAction(names, handler) {
  for (const name of names) {
    if (adminActions.has(name)) throw Error('Повтор действия ' + name);
    adminActions.set(name, handler);
  }
}
