Hola claude, actualmente ya tenemos desarrollado un framework que se encargue de
mejorar las estrategias de inversion. La idea de este framework es que nos sirva
para estudiar correlaciones con indicadores de inversion para mejorar / filtrar
trades fallidos de las estrategias agregando otros indicadores de filtro. Para
ello hemos trabajado en algunos notebook ipynb y creamos un manual que explica
el paso a paso de como trabajar con esos indicadores.

quiero que actues como un ingeniero de software para desarrollar todos los
componentes usando arquitectura modularizada que nos ayude a crear los modulos
encados de servirnos como utilidades para mejorar nuestras estrategias. Teniendo
esto en mente quiero:

1. lee el archivo playground/MANUAL_OPTIMIZACION_ESTRATEGIAS.md para entender
   como va a ser el proceso de optimizacion
2. lee el notebook playground/RSILongParcialTrailing.ipynb para tener un ejemplo de los
   codigos que queremos implementar en nuestro framework
3. en la carpeta de este proyecto crea una carpeta donde vamos a guardar las
   velas que descarguemos llamada "candlesticks"
4. en la carpeta de este proyecto crea una carpeta donde vamos a guardar los
   registros de los trades llamado "records"

el resto va por tu cuenta.

Finalmente quiero que en este mismo proyecto crees un archivo .ipynb que nos
permita hacer todo el paso a paso que indica el manual pero ahora usando los
componentes de este framework, el objetivo de todo esto es podes reusar codigo y aprovechar la libreria para tener un notebook mas compacto que nos permita visualizar el progreso de la optimizacion de una manera mas comoda
